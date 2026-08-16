"""
LLM Generator for PADER report section narratives.

Provider-abstraction over the Google Generative AI API (Gemma) with grounded,
section-specific, config-driven prompting. A "mock" provider is available for
deterministic offline testing.
"""
import os
import json
import re
import time
import random
import requests
from typing import Dict, Any, Optional, List

from dotenv import load_dotenv
from src.config import ReportConfig, LLMConfig

load_dotenv()


class LLMGenerator:
    """Generates report section narratives using an LLM with grounded data."""

    def __init__(self, config: ReportConfig):
        self.config = config
        self.cfg: LLMConfig = config.llm

        if self.cfg.provider == "mock":
            self.api_key = "mock"
        else:
            self.api_key = os.getenv("GOOGLE_API_KEY")
            if not self.api_key:
                raise ValueError("GOOGLE_API_KEY environment variable not set")
        self.base_url = "https://generativelanguage.googleapis.com/v1beta"
        self.usage = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}

    def usage_summary(self) -> Dict[str, int]:
        return dict(self.usage)

    # ------------------------------------------------------------------ #
    # Generation
    # ------------------------------------------------------------------ #
    def generate_section(self, section: str, data: Dict[str, Any],
                         context: Optional[str] = None) -> str:
        prompt = self._build_prompt(section, data, context)
        raw = self._call_provider(prompt, data)
        content = self._extract_content(raw)
        return self._ensure_complete(section, data, content)

    def _call_provider(self, prompt: str, data: Dict[str, Any]) -> str:
        if self.cfg.provider == "mock":
            return self._mock_response(prompt, data)
        return self._call_google(prompt)

    def _call_google(self, prompt: str) -> str:
        url = f"{self.base_url}/models/{self.cfg.model}:generateContent?key={self.api_key}"
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": self.cfg.temperature,
                "maxOutputTokens": self.cfg.max_output_tokens,
                "topP": 0.8,
                "topK": 40,
            },
        }
        for attempt in range(1, self.cfg.max_retries + 1):
            try:
                response = requests.post(url, json=payload, timeout=self.cfg.timeout)
                response.raise_for_status()
                result = response.json()
                usage = result.get("usageMetadata", {})
                self.usage["prompt_tokens"] += int(usage.get("promptTokenCount", 0))
                self.usage["completion_tokens"] += int(usage.get("candidatesTokenCount", 0))
                self.usage["total_tokens"] += int(usage.get("totalTokenCount", 0))
                if "candidates" in result and len(result["candidates"]) > 0:
                    return result["candidates"][0]["content"]["parts"][0]["text"]
                raise ValueError(f"Unexpected response format: {result}")
            except (requests.exceptions.RequestException, ValueError) as e:
                if attempt == self.cfg.max_retries:
                    raise
                delay = min(2 ** attempt, 30) + random.uniform(0, 1)
                print(f"  API error (attempt {attempt}/{self.cfg.max_retries}): {e} — retrying in {delay:.1f}s...")
                time.sleep(delay)

    def _mock_response(self, prompt: str, data: Dict[str, Any]) -> str:
        """Deterministic, DATA-DRIVEN fake LLM output for offline tests
        (never shipped to regulators). Mirrors the pipeline's data packets,
        so it generalizes to any dataset/config the same way the real
        provider does."""
        section = self._detect_section(prompt)
        product = self.config.product_name
        if section == "executive_summary":
            total = data.get("total_cases", "N/A")
            serious = data.get("serious_vs_non_serious", {}).get("serious", "N/A")
            non_serious = data.get("serious_vs_non_serious", {}).get("non-serious", "N/A")
            return (f"During the current reporting interval, a total of {total} adverse experience "
                    f"cases were received for {product}. Of these, {serious} were classified as "
                    f"serious and {non_serious} as non-serious.")
        if section == "demographics":
            age = data.get("age_groups", {})
            sex = data.get("sex_distribution", {})
            age_str = ", ".join(f"{k} ({v})" for k, v in age.items()) if age else "N/A"
            female = sex.get("female", 0)
            male = sex.get("male", 0)
            nr = sex.get("not_reported", sex.get("not reported", 0))
            return (f"A total of {data.get('total_cases', 'N/A')} reports were received, "
                    f"representing {data.get('unique_cases', 'N/A')} unique patients. "
                    f"The age distribution included {age_str}. Sex was reported as female for "
                    f"{female} and male for {male} patients, with {nr} not reported.")
        if section == "reactions":
            common = data.get("common_reactions", [])
            serious = data.get("serious_reactions", [])
            top_c = ", ".join(f"{r['reaction']} ({r['count']})" for r in common[:3]) or "N/A"
            top_s = ", ".join(f"{r['reaction']} ({r['count']})" for r in serious[:2]) or "N/A"
            return (f"The most common adverse reactions were {top_c}. "
                    f"Serious reactions included {top_s}.")
        if section == "outcomes":
            outcomes = data.get("outcomes", {})
            top = ", ".join(f"{k} ({v})" for k, v in outcomes.items()) or "N/A"
            fatal = outcomes.get("fatal", 0)
            return (f"Outcome information was available for the reported cases: {top}. "
                    f"Of these, {fatal} cases resulted in a fatal outcome.")
        if section == "temporal_trends":
            monthly = data.get("temporal_trends", {}).get("monthly_counts", {})
            if monthly:
                peak = max(monthly.items(), key=lambda kv: kv[1])
                trough = min(monthly.items(), key=lambda kv: kv[1])
                return (f"Reporting spanned {min(monthly)} to {max(monthly)}. Monthly counts "
                        f"peaked at {peak[1]} reports in {peak[0]} and were lowest at "
                        f"{trough[1]} in {trough[0]}.")
            return "Temporal data were insufficient for trend analysis."
        if section == "label_review":
            lr = data.get("label_review", {})
            groups = lr.get("groups", {})
            unexpected = groups.get("unexpected", [])
            top_unexpected = (unexpected[0]["reaction"] + f" ({unexpected[0]['count']})"
                              if unexpected else "none")
            return (f"Preliminary computational label screening identified {top_unexpected} as "
                    f"unexpected, meaning not listed in the curated product label. This finding "
                    f"requires medical review before regulatory interpretation.")
        if section == "compliance":
            exp = data.get("expedited", {})
            return (f"Per ICH E2A, {exp.get('seven_day_obligations', 'N/A')} fatal serious cases "
                    f"create a 7-day expedited obligation and "
                    f"{exp.get('fifteen_day_obligations', 'N/A')} other serious cases a 15-day "
                    f"obligation. These obligations are computed from reported data and remain "
                    f"pending case-level medical review.")
        return "Mock narrative paragraph for the requested section with enough words to be valid."

    @staticmethod
    def _detect_section(prompt: str) -> str:
        lowered = prompt.lower()
        mapping = {
            "executive summary": "executive_summary",
            "patient demographics": "demographics",
            "adverse reactions": "reactions",
            "outcomes section": "outcomes",
            "outcomes distribution": "outcomes",
            "temporal analysis": "temporal_trends",
            "signal and label review": "label_review",
            "expedited reporting": "compliance",
        }
        for key, value in mapping.items():
            if key in lowered:
                return value
        if "demographics" in lowered:
            return "demographics"
        if "temporal" in lowered:
            return "temporal_trends"
        return "outcomes"

    def _ensure_complete(self, section: str, data: Dict[str, Any], content: str) -> str:
        """Guarantee the requested number of complete paragraphs AND that every
        figure in the data packet appears in the narrative. If the model omitted
        figures (e.g. wrote only the serious reaction list), deterministic
        grounded fallback paragraphs are appended until coverage is complete."""
        paragraphs = [p for p in content.split("\n\n") if p.strip()]
        complete = [p for p in paragraphs if p.rstrip().endswith(".")]
        if not complete:
            complete = paragraphs
        target = self._paragraph_target(section)
        joined = "\n\n".join(complete)
        while (len(complete) < target or not self._figures_covered(data, joined)
               or self._sentence_count(joined) < 3):
            fallback = self._deterministic_paragraph(section, data)
            if not fallback or fallback in complete:
                break
            complete.append(fallback)
            joined = "\n\n".join(complete)
        # Keep a bounded window, but never drop appended coverage fallbacks:
        # cap only at 2x the target (model draft+final pairs), not at the target.
        return "\n\n".join(complete[-max(target * 2, 4):]).strip()

    @staticmethod
    def _sentence_count(text: str) -> int:
        return len(re.findall(r"[.!?](?:\s|$)", text))

    @staticmethod
    def _figures_covered(data: Dict[str, Any], content: str) -> bool:
        """True if every positive integer in the data packet appears in content."""
        numbers = set()

        def walk(obj):
            if isinstance(obj, dict):
                for v in obj.values():
                    walk(v)
            elif isinstance(obj, list):
                for v in obj:
                    walk(v)
            elif isinstance(obj, (int, float)):
                numbers.add(int(obj))

        walk(data)
        return all(str(n) in content for n in numbers if n > 0)

    def _paragraph_target(self, section: str) -> int:
        for s in self.config.sections:
            if s.key == section:
                return s.paragraphs
        return 2

    # ------------------------------------------------------------------ #
    # Content cleaning
    # ------------------------------------------------------------------ #
    @staticmethod
    def _extract_content(text: str) -> str:
        """Extract only the final report paragraphs from model output."""
        text = re.sub(r'<thinking>.*?</thinking>', '', text, flags=re.DOTALL)
        text = re.sub(r'\s\*\s', '\n', text)
        text = re.sub(r'^"|"$', '', text, flags=re.MULTILINE)

        planning_start = re.compile(
            r'^(check|wait|note|let me|i will|i need|if i|but i|perhaps|'
            r'actually|ensure|this is|looking at|since the|or if|'
            r'self-correction|self correction|correction|the prompt)',
            re.IGNORECASE
        )
        planning_content = re.compile(
            r'\b(constraints?|no bullets|no thinking|no intro|no outro|'
            r'formal paragraph|formal style|prompt says|do not include any|'
            r'n/a \(not used|i must use|task: write|dates like|check|'
            r'during drafting|self-correction|self correction|just the numbers|'
            r'only the numbers|ensure i don.t|ensure i do not|'
            r'grounding rule|prompt asks|prompt instruction|p1\b|'
            r'outcomes requiring attention|paragraph \d+ requirements|'
            r'not safety conclusions|peaks/troughs|requirements:|input data)\b',
            re.IGNORECASE
        )
        instruction_start = re.compile(
            r'^(general overview|describe|mention|focus|highlight|analyze|'
            r'state whether|note|conclude|list|explain|summarize)\b',
            re.IGNORECASE
        )
        label_prefix = re.compile(
            r'^\*?\s*(?:(?:revised|final|refining|drafting|draft)\s+)?'
            r'(?:paragraph\s*\d*\s*|para\s*\d*\s*|p\s*\d*\s*)'
            r'(?:\w+\s*){0,8}?\**\s*'
            r'(?:\([^)]*\))?\s*:\s*\*?\s*',
            re.IGNORECASE
        )
        bare_label = re.compile(
            r'^\*?\s*(?:draft|final|revised|refining|paragraph|para)\s*:\s*\*?\s*',
            re.IGNORECASE
        )

        paragraphs: List[str] = []
        current_para: List[str] = []

        for line in text.split('\n'):
            stripped = line.strip()
            if not stripped:
                if current_para:
                    paragraphs.append(' '.join(current_para))
                    current_para = []
                continue

            cleaned = label_prefix.sub('', stripped)
            cleaned = bare_label.sub('', cleaned)
            cleaned = re.sub(r'^\*\s*', '', cleaned)
            cleaned = cleaned.strip('"').strip()

            if planning_start.match(cleaned) or planning_content.search(cleaned) \
                    or instruction_start.match(cleaned) \
                    or re.search(r'\bwait[,.]\s', cleaned, re.IGNORECASE):
                continue

            # Drop verbatim echoes of the data packet (e.g. "Serious reactions: ...",
            # "Countries: EU (356), ...", "Age: ...", "Geographic distribution (...)")
            if re.match(
                    r"^(common|serious|top|countries|country|age|sex|outcomes?|reactions?|"
                    r"geographic distribution|monthly counts)\s*[\s:\(]", cleaned, re.IGNORECASE) \
                    and ("(" in cleaned or ":" in cleaned):
                continue

            # Drop LLM arithmetic ("Total cases = 513 + ... = 1400."): final
            # regulatory prose never contains "=" expressions.
            if "=" in cleaned and re.search(r"\d", cleaned):
                continue

            # Drop verbatim JSON echoes of the data packet (e.g.
            # 'Input Data: Outcome distribution: {"recovered/resolved": 513...}')
            if re.search(r'\{\s*["\']', cleaned):
                continue

            word_count = len(cleaned.split())
            if word_count > 10 and ('.' in cleaned or ',' in cleaned):
                current_para.append(cleaned)

        if current_para:
            paragraphs.append(' '.join(current_para))

        if paragraphs:
            deduped = LLMGenerator._dedupe_paragraphs(paragraphs)
            return '\n\n'.join(deduped).strip()

        return text.strip()

    @staticmethod
    def _dedupe_paragraphs(paragraphs: List[str]) -> List[str]:
        """Remove near-identical paragraphs (draft/final pairs).

        Merges against ALL previously kept paragraphs (pairs can be
        interleaved), only when word-overlap is high AND the number sets are
        identical: paragraphs that differ in any figure (e.g. the all-reactions
        list with 60 vs the serious list with 59) are never merged.
        """
        def numbers_of(p: str):
            return {int(n) for n in re.findall(r"\d+", p)}

        result: List[str] = []
        for para in paragraphs:
            merged = False
            for i, kept in enumerate(result):
                kept_words = set(kept.lower().split())
                cur_words = set(para.lower().split())
                if kept_words and cur_words:
                    overlap = len(kept_words & cur_words) / min(len(kept_words), len(cur_words))
                    if overlap > 0.5 and numbers_of(kept) == numbers_of(para):
                        result[i] = kept if len(kept) >= len(para) else para
                        merged = True
                        break
            if not merged:
                result.append(para)
        return result

    # ------------------------------------------------------------------ #
    # Deterministic fallback (grounded, no LLM)
    # ------------------------------------------------------------------ #
    def _deterministic_paragraph(self, section: str, data: Dict[str, Any]) -> str:
        product = self.config.product_name
        if section == "executive_summary":
            total = data.get('total_cases', 'N/A')
            serious = data.get('serious_vs_non_serious', {}).get('serious', 'N/A')
            non_serious = data.get('serious_vs_non_serious', {}).get('non-serious', 'N/A')
            return (f"A total of {total} adverse event reports for {product} were received "
                    f"during the reporting period, of which {serious} were classified as serious "
                    f"and {non_serious} as non-serious. All reports were processed in accordance "
                    f"with applicable pharmacovigilance regulations.")
        if section == "demographics":
            age = data.get('age_groups', {})
            sex = data.get('sex_distribution', {})
            age_str = ", ".join(f"{k} ({v})" for k, v in age.items()) if age else "N/A"
            female = sex.get("female", 0)
            male = sex.get("male", 0)
            return (f"A total of {data.get('total_cases', 'N/A')} adverse event reports were "
                    f"received, representing {data.get('unique_cases', 'N/A')} unique patients. "
                    f"The age distribution included {age_str}. Sex was reported as female for "
                    f"{female} patients and male for {male} patients.")
        if section == "reactions":
            reactions = data.get('common_reactions', [])
            serious = data.get('serious_reactions', [])
            top = ", ".join(f"{r['reaction']} ({r['count']})" for r in reactions[:5]) if reactions else "N/A"
            top_serious = ", ".join(f"{r['reaction']} ({r['count']})" for r in serious[:3]) if serious else "N/A"
            return (f"The most frequently reported adverse reactions for {product} were {top}. "
                    f"Serious reports were led by {top_serious}.")
        if section == "outcomes":
            outcomes = data.get('outcomes', {})
            top = ", ".join(f"{k} ({v})" for k, v in outcomes.items()) if outcomes else "N/A"
            fatal = outcomes.get("fatal", 0)
            return (f"Outcome information was available for the reported cases: {top}. "
                    f"Fatal cases numbered {fatal}.")
        if section == "temporal_trends":
            tt = data.get('temporal_trends', {})
            monthly = tt.get('monthly_counts', {})
            if monthly:
                peak = max(monthly.items(), key=lambda kv: kv[1])
                trough = min(monthly.items(), key=lambda kv: kv[1])
                return (f"Reporting was distributed across the period, peaking at {peak[1]} reports "
                        f"in {peak[0]} and lowest at {trough[1]} in {trough[0]}.")
            return "Temporal data were insufficient for trend analysis."
        if section == "label_review":
            lr = data.get("label_review", {})
            groups = lr.get("groups", {})
            unexpected = groups.get("unexpected", [])
            top_unexpected = (unexpected[0]["reaction"] + f" ({unexpected[0]['count']})"
                              if unexpected else "none")
            return (f"Preliminary computational label screening identified {top_unexpected} as not "
                    f"listed in the curated product label; this requires medical review before "
                    f"regulatory interpretation.")
        if section == "compliance":
            exp = data.get("expedited", {})
            return (f"Based on reported data, {exp.get('seven_day_obligations', 'N/A')} fatal serious "
                    f"cases fall under the 7-day expedited obligation and "
                    f"{exp.get('fifteen_day_obligations', 'N/A')} other serious cases under the "
                    f"15-day obligation per ICH E2A. These figures are derived from the reported "
                    f"data and remain pending case-level medical review.")
        return ""

    # ------------------------------------------------------------------ #
    # Prompt assembly (config-driven)
    # ------------------------------------------------------------------ #
    def _build_prompt(self, section: str, data: Dict[str, Any],
                      context: Optional[str] = None) -> str:
        product = self.config.product_name
        report_type = self.config.report_type
        guidance = self.config.paragraph_guidance.get(section, "")

        system = (
            f"IMPORTANT: Output ONLY the final report paragraphs below. "
            f"Do NOT include any bullets, thinking, reasoning, rules, drafts, "
            f"revisions, checks, or planning text. Write {self._paragraph_target(section)} "
            f"formal regulatory paragraphs using ONLY the numbers provided. "
            f"Begin directly with the first sentence of Paragraph 1.\n\n"
            f"{self.config.grounding_rule}"
        )

        section_prompts = {
            "executive_summary": f"""{system}

Write an Executive Summary for a {report_type} report on {product}.

Total cases: {data.get('total_cases', 'N/A')}
Serious: {data.get('serious_vs_non_serious', {}).get('serious', 'N/A')}
Non-serious: {data.get('serious_vs_non_serious', {}).get('non-serious', 'N/A')}

{guidance}""",

            "demographics": f"""{system}

Write a Patient Demographics section for a {report_type} report on {product}.

Total adverse event reports: {data.get('total_cases', 'N/A')}
Unique patients: {data.get('unique_cases', 'N/A')}
Age distribution (counts per group): {json.dumps(data.get('age_groups', {}))}
Sex distribution: {json.dumps(data.get('sex_distribution', {}))}
Country distribution: {json.dumps(data.get('country_distribution', {}))}

Note: the number of unique patients is {data.get('unique_cases', 'N/A')}. Some reports lack age or sex data; describe them as not reported.
{guidance}""",

            "reactions": f"""{system}

Write an Adverse Reactions section for a {report_type} report on {product}.

Common reactions: {json.dumps(data.get('common_reactions', []))}
Serious reactions: {json.dumps(data.get('serious_reactions', []))}

{guidance}""",

            "outcomes": f"""{system}

Write an Outcomes section for a {report_type} report on {product}.

Outcome distribution: {json.dumps(data.get('outcomes', {}))}

{guidance}""",

            "temporal_trends": f"""{system}

Write a Temporal Analysis section for a {report_type} report on {product}.

Period: {data.get('temporal_trends', {}).get('earliest', 'N/A')} to {data.get('temporal_trends', {}).get('latest', 'N/A')}
Monthly counts: {json.dumps(data.get('temporal_trends', {}).get('monthly_counts', {}))}

{guidance}""",

            "label_review": f"""{system}

Write a Signal and Label Review section for a {report_type} report on {product}.

Computed preliminary label screening (deterministic):
{json.dumps(data.get('label_review', {}))}

Use ONLY the computed classification and counts. Do NOT state that a reaction
is definitively unexpected or expected - this is a preliminary computational
screening requiring medical review.

{guidance}""",

            "compliance": f"""{system}

Write an Expedited Reporting and Compliance section for a {report_type} report on {product}.

Computed expedited reporting obligations (deterministic, ICH E2A):
{json.dumps(data.get('expedited', {}))}

{guidance}""",
        }

        return section_prompts.get(section, f"{system}\n\nWrite content for: {section}")
