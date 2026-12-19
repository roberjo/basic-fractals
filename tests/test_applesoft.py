import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import applesoft  # noqa: E402
from applesoft import TOKEN, detokenize, lint_source, tokenize_program, tokenize_text  # noqa: E402


def toks(text):
    return [i.value for i in tokenize_text(text)]


def read(path):
    with open(os.path.join(ROOT, path), encoding="utf-8") as f:
        return f.read()


class TokenizerTest(unittest.TestCase):
    def test_simple_line_bytes(self):
        prog = tokenize_program('10 PRINT "HI"\n')
        # link to $080B (4 header + 5 body + 1 end byte), line 10, PRINT, "HI", end of line, end of program
        self.assertEqual(prog, bytes([0x0B, 0x08, 10, 0, 0xBA]) + b'"HI"' + b"\0\0\0")

    def test_spaces_are_dropped_outside_strings(self):
        self.assertEqual(toks("X = 1"), toks("X=1"))
        self.assertIn(ord(" "), toks('PRINT "A B"'))

    def test_keyword_inside_a_name_is_still_a_keyword(self):
        # The trap that broke the original FRACTAL.BAS
        self.assertIn(TOKEN["OR"], toks("COLORSCHEME = 1"))

    def test_a_then_reads_as_at(self):
        self.assertEqual(toks("IF PA THEN 10")[2], TOKEN["AT"])

    def test_rom_special_cases_for_at(self):
        self.assertIn(TOKEN["TO"], toks("FOR I = A TO B"))
        self.assertNotIn(TOKEN["AT"], toks("FOR I = A TO B"))
        self.assertEqual(toks("X = ATN(1)")[2], TOKEN["ATN"])

    def test_question_mark_is_print(self):
        self.assertEqual(toks("?X"), [TOKEN["PRINT"], ord("X")])

    def test_rem_and_data_are_literal(self):
        self.assertEqual(toks("REM FOR TO")[1:], [ord(c) for c in " FOR TO"])
        self.assertEqual(toks("DATA TO,AT:PRINT")[1:6], [ord(c) for c in " TO,A"])
        self.assertEqual(toks("DATA TO,AT:PRINT")[-1], TOKEN["PRINT"])

    def test_round_trip_and_links(self):
        prog = tokenize_program(read("FRACTAL.BAS"))
        listing = detokenize(prog)  # raises if a link pointer is wrong
        self.assertTrue(listing.startswith("10 LOMEM: 16384: GOTO 1000"))
        self.assertLess(0x0801 + len(prog), 0x2000, "program must end below hi-res page 1")


class LinterTest(unittest.TestCase):
    def messages(self, src):
        return [i.message for i in lint_source(src)]

    def test_new_program_is_clean(self):
        self.assertEqual(lint_source(read("FRACTAL.BAS")), [])

    def test_catches_every_bug_in_version_1(self):
        msgs = "\n".join(self.messages(read("tests/fixtures/FRACTAL_v1.BAS")))
        self.assertIn("COLORSCHEME hides the keyword OR", msgs)
        self.assertIn("WHILE is not Applesoft", msgs)
        self.assertIn("WEND is not Applesoft", msgs)
        self.assertIn("MOD is not Applesoft", msgs)
        self.assertIn("XMAX and XMIN", msgs)
        self.assertIn("YMAX and YMIN", msgs)

    def test_two_letter_names(self):
        self.assertTrue(any("same variable" in m for m in self.messages("10 SCORE = 1: SCALE% = 2: SC = 3\n20 SCORE = SCOPE\n")))
        # different types are different variables
        self.assertEqual(self.messages("10 AB = 1: AB$ = \"X\": AB%(1) = 2\n"), [])

    def test_spaced_keyword(self):
        self.assertTrue(any("'A T' is read as the keyword AT" in m
                            for m in self.messages("10 IF PA THEN 10\n")))

    def test_missing_jump_target_and_order(self):
        msgs = self.messages("20 GOTO 30\n10 ON X GOSUB 20,40\n")
        self.assertTrue(any("missing line 30" in m for m in msgs))
        self.assertTrue(any("missing line 40" in m for m in msgs))
        self.assertTrue(any("ascending" in m for m in msgs))

    def test_qbasic_listing_is_rejected(self):
        src = read("tests/fixtures/SpaceTrader3000_sample.bas")
        self.assertTrue(any("no line number" in m for m in self.messages(src)))

    def test_lowercase_and_unicode(self):
        msgs = self.messages('10 print "ok"\n20 PRINT "╔"\n')
        self.assertTrue(any("lowercase" in m for m in msgs))
        self.assertTrue(any("can't type or show" in m for m in msgs))

    def test_colon_in_unquoted_data(self):
        msgs = self.messages("10 DATA JULIA: THE CLASSIC,1,2\n")
        self.assertTrue(any("ends the DATA statement" in m for m in msgs))
        # Quoted, or a colon followed by real code, is fine.
        self.assertEqual(self.messages('10 DATA "JULIA: THE CLASSIC",1,2\n'), [])
        self.assertEqual(self.messages("10 DATA 1,2: PRINT 3\n"), [])
        self.assertEqual(self.messages("10 DATA 1,2: X = 3\n"), [])

    def test_string_wider_than_screen(self):
        msgs = self.messages('10 PRINT "' + "X" * 41 + '"\n')
        self.assertTrue(any("40-column" in m for m in msgs))
        self.assertEqual(self.messages('10 PRINT "' + "X" * 40 + '"\n'), [])

    def test_cli_exit_codes(self):
        self.assertEqual(applesoft.main(["applesoft.py", "lint", os.path.join(ROOT, "FRACTAL.BAS")]), 0)
        self.assertEqual(applesoft.main(["applesoft.py", "lint",
                                         os.path.join(ROOT, "tests/fixtures/FRACTAL_v1.BAS")]), 1)


class DataTest(unittest.TestCase):
    def test_read_splits_like_applesoft(self):
        lines = applesoft.parse_source('10 DATA A B , "C:D",3: PRINT 4\n20 DATA E\n')
        self.assertEqual(applesoft.data_values(lines), ["A B", "C:D", "3", "E"])

    def test_famous_places_read_cleanly(self):
        """Lines 3520/3540 READ N$ and six numbers, nine times."""
        values = applesoft.data_values(applesoft.parse_source(read("FRACTAL.BAS")))
        self.assertEqual(len(values), 9 * 7)
        for k in range(9):
            name, *nums = values[k * 7:k * 7 + 7]
            self.assertTrue(name, k)
            for v in nums:
                float(v)  # READ into a numeric variable: SYNTAX ERROR if this fails


if __name__ == "__main__":
    unittest.main()
