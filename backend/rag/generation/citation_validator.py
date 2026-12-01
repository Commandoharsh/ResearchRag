import re


class CitationValidator:
    CITATION_PATTERN = re.compile(
        r"\[\s*((?:SOURCE\s+\d+)(?:\s*,\s*(?:SOURCE\s+)?\d+)*)\s*\]",
        re.IGNORECASE,
    )
    SOURCE_NUMBER_PATTERN = re.compile(r"SOURCE\s+(\d+)", re.IGNORECASE)

    def validate(self, citation_ids: list[int], source_count: int) -> list[int]:
        return sorted({
            citation_id for citation_id in citation_ids
            if 1 <= citation_id <= source_count
        })

    def remove_invalid(self, answer: str, source_count: int) -> str:
        def replace(match):
            valid = []
            for value in self.SOURCE_NUMBER_PATTERN.findall(match.group(1)):
                number = int(value)
                if 1 <= number <= source_count:
                    valid.append(number)
            return " ".join(f"[SOURCE {number}]" for number in sorted(set(valid)))
        return self.CITATION_PATTERN.sub(replace, answer)
