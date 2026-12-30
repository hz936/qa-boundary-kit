import json
import unittest

from qa_boundary_kit import SpecError, generate_cases, render


class GenerateCasesTest(unittest.TestCase):
    def test_integer_boundaries(self):
        cases = generate_cases(
            {"fields": [{"name": "quantity", "type": "integer", "min": 1, "max": 99}]}
        )
        by_input = {case.input: case.expected for case in cases if isinstance(case.input, int)}
        self.assertEqual(by_input[0], "reject")
        self.assertEqual(by_input[1], "accept")
        self.assertEqual(by_input[99], "accept")
        self.assertEqual(by_input[100], "reject")
        self.assertTrue(any(case.category == "missing" for case in cases))

    def test_string_length_boundaries(self):
        cases = generate_cases(
            {"fields": [{"name": "username", "type": "string", "min_length": 3, "max_length": 5}]}
        )
        lengths = {
            len(case.input): case.expected
            for case in cases
            if isinstance(case.input, str) and case.input.startswith("a")
        }
        self.assertEqual(lengths[2], "reject")
        self.assertEqual(lengths[3], "accept")
        self.assertEqual(lengths[5], "accept")
        self.assertEqual(lengths[6], "reject")

    def test_enum_and_optional_field(self):
        cases = generate_cases(
            {
                "fields": [
                    {
                        "name": "payment",
                        "type": "enum",
                        "values": ["card", "cash"],
                        "required": False,
                    }
                ]
            }
        )
        self.assertTrue(any(case.input == "card" and case.expected == "accept" for case in cases))
        self.assertTrue(any(case.input == "__invalid__" and case.expected == "reject" for case in cases))
        missing = [case for case in cases if case.category == "missing"]
        self.assertEqual(missing[0].expected, "accept")

    def test_invalid_spec(self):
        with self.assertRaises(SpecError):
            generate_cases({"fields": [{"name": "age", "type": "integer", "min": 10, "max": 1}]})
        with self.assertRaises(SpecError):
            generate_cases({"fields": [{"name": "x", "type": "unknown-type"}]})

    def test_render_formats(self):
        cases = generate_cases({"fields": [{"name": "agree", "type": "boolean"}]})
        self.assertIn("| TC-001 | agree |", render(cases, "md"))
        self.assertIn("TC-001,agree,valid,true,accept", render(cases, "csv"))
        payload = json.loads(render(cases, "json"))
        self.assertEqual(payload[0]["field"], "agree")



class DateFieldTests(unittest.TestCase):
    def test_date_boundaries(self):
        cases = generate_cases({"fields":[{"name":"start","type":"date","min":"2026-01-10","max":"2026-01-20"}]})
        by_input = {str(c.input): c.expected for c in cases}
        self.assertEqual(by_input["2026-01-09"], "reject")
        self.assertEqual(by_input["2026-01-10"], "accept")
        self.assertEqual(by_input["2026-01-21"], "reject")
        self.assertTrue(any(c.category=="invalid-format" for c in cases))
    def test_bad_date_spec(self):
        with self.assertRaises(Exception):
            generate_cases({"fields":[{"name":"d","type":"date","min":"2026-02-30"}]})

if __name__ == "__main__":
    unittest.main()
