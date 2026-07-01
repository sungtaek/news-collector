from __future__ import annotations

import sys
import types
import unittest

from news_collector.fetcher import count_paragraphs, is_failed_extraction, normalize_text
from news_collector.metadata import clean_summary_text, filter_summary_candidates, fit_summary_to_max_chars, make_summary


class ExtractionQualityTests(unittest.TestCase):
    def test_failed_extraction_when_empty_or_too_short(self) -> None:
        self.assertTrue(is_failed_extraction(None))
        self.assertTrue(is_failed_extraction(""))
        self.assertTrue(is_failed_extraction("짧은 본문"))
        self.assertTrue(is_failed_extraction("a" * 299))
        self.assertTrue(is_failed_extraction("a" * 300))

    def test_successful_extraction_when_long_enough_and_multi_paragraph(self) -> None:
        text = ("a" * 150) + "\n" + ("b" * 150)
        self.assertFalse(is_failed_extraction(text))

    def test_count_paragraphs_ignores_blank_lines(self) -> None:
        self.assertEqual(count_paragraphs("첫 줄\n\n둘째 줄"), 2)


    def test_normalize_text_strips_blank_lines(self) -> None:
        self.assertEqual(normalize_text(" 첫 줄 \n\n 둘째 줄 "), "첫 줄\n둘째 줄")


    def test_clean_summary_text_removes_emoji_and_symbols(self) -> None:
        self.assertEqual(clean_summary_text("첫 문장 🚀 #뉴스 @기자"), "첫 문장 뉴스 기자")

    def test_make_summary_selects_relevant_paragraphs(self) -> None:
        text = "\n".join([
            "반도체 시장은 올해 수요 회복과 가격 반등으로 성장세를 보이고 있다.",
            "스포츠 경기 결과와 선수 이적 소식은 이번 기사 핵심과 관련이 낮다.",
            "반도체 기업들은 인공지능 서버 투자 확대에 맞춰 고대역폭 메모리 공급을 늘리고 있다.",
            "반도체 업계는 하반기에도 인공지능 수요가 실적 개선을 이끌 것으로 보고 있다.",
        ])

        summary = make_summary(text, method="extractive")

        self.assertIsNotNone(summary)
        self.assertIn("반도체 시장", summary or "")
        self.assertIn("인공지능", summary or "")
        self.assertLessEqual(len((summary or "").splitlines()), 3)

    def test_make_summary_uses_kss_when_available(self) -> None:
        fake_kss = types.ModuleType("kss")

        class FakeKss:
            def __init__(self, module_name: str) -> None:
                self.module_name = module_name

            def __call__(self, text: str, **kwargs):
                if self.module_name == "clean_news":
                    return text.replace("저작권자 문구", "")
                if self.module_name == "summarize_sentences":
                    assert kwargs.get("backend") == "fast"
                    return ["첫 번째 핵심 문장입니다.", "두 번째 핵심 문장입니다."]
                raise AssertionError(self.module_name)

        fake_kss.Kss = FakeKss
        original = sys.modules.get("kss")
        sys.modules["kss"] = fake_kss
        try:
            self.assertEqual(
                make_summary("본문입니다. 저작권자 문구", method="extractive"),
                "첫 번째 핵심 문장입니다.\n두 번째 핵심 문장입니다.",
            )
        finally:
            if original is None:
                sys.modules.pop("kss", None)
            else:
                sys.modules["kss"] = original


    def test_filter_summary_candidates_removes_title_like_sentence(self) -> None:
        candidates = [
            "문 전 대통령과 오찬 회동 통합 행보 본격화",
            "문재인 전 대통령은 오늘 주요 인사들과 오찬을 하며 당 통합 방안을 논의했습니다.",
        ]

        self.assertEqual(
            filter_summary_candidates(candidates, title="문 전 대통령과 오찬 회동 통합 행보 본격화"),
            ["문재인 전 대통령은 오늘 주요 인사들과 오찬을 하며 당 통합 방안을 논의했습니다."],
        )



    def test_filter_summary_candidates_removes_quotes_boilerplate_and_duplicates(self) -> None:
        candidates = [
            "핵심 정책 변화가 오늘 국회에서 논의됐습니다.",
            "[윤건영 민주당 의원 : 발언 문장은 요약 후보에서 제외돼야 합니다.]",
            "핵심 정책 변화가 오늘 국회에서 논의됐습니다.",
            "제보는 카카오톡 okjebo 저작권자 문구입니다.",
            "정부는 후속 대책을 다음 주 발표할 예정입니다.",
        ]

        self.assertEqual(
            filter_summary_candidates(candidates),
            [
                "핵심 정책 변화가 오늘 국회에서 논의됐습니다.",
                "정부는 후속 대책을 다음 주 발표할 예정입니다.",
            ],
        )


    def test_fit_summary_to_max_chars_keeps_whole_lines(self) -> None:
        summary = "첫 번째 핵심 문장입니다.\n두 번째 핵심 문장입니다.\n세 번째 핵심 문장입니다."

        fitted = fit_summary_to_max_chars(summary, 32)

        self.assertEqual(fitted, "첫 번째 핵심 문장입니다.\n두 번째 핵심 문장입니다.")

    def test_fit_summary_to_max_chars_truncates_only_when_first_line_is_too_long(self) -> None:
        summary = "첫 번째 핵심 문장이 너무 길어서 제한 길이를 넘습니다. 두 번째 문장입니다."

        fitted = fit_summary_to_max_chars(summary, 24)

        self.assertIsNotNone(fitted)
        self.assertLessEqual(len(fitted or ""), 24)


    def test_make_summary_can_be_disabled(self) -> None:
        self.assertIsNone(make_summary("본문", method="none"))


if __name__ == "__main__":
    unittest.main()
