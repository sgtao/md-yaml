"""README の依頼文の例の検査。SKILL.md と --prompt の例は test_prompt.py にある。

本文は架空のものだけ。実行：python3 -m unittest discover -s tests
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, HERE)



def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return f.read()


class Requests(unittest.TestCase):
    def test_request_examples_name_the_inputs_parts_and_output(self):
        text = read("README.md")
        part = text[text.index("\n## LLM に頼むとき\n"):]
        part = part[:part.index("\n## ", 5)]
        found = re.findall(r"^```text\n(.*?)^```$", part, re.M | re.S)
        self.assertGreaterEqual(len(found), 2)
        for request in found:
            for label in ("対象：", "取り出す節：", "出力先："):
                self.assertRegex(request, r"(?m)^" + label + r".+", request)


if __name__ == "__main__":
    unittest.main()
