import re

from lark import Lark

from .grammar import grammar, data
from .levels import LevelNormalizer
from .transformer import Nemeth2TexTransformer


# Abbreviated function names are parsed as letter runs; turn them into LaTeX commands (\log, \sin, ...)
# so MathJax sets them upright and MathCAT/A8M read them as functions instead of spelling l o g.
_FUNCTIONS = sorted(
	["arcsin", "arccos", "arctan", "sinh", "cosh", "tanh", "sin", "cos", "tan", "cot", "sec", "csc",
	"log", "ln", "exp", "max", "min", "det"],
	key=len, reverse=True,
)
# A whole letter run not preceded by a backslash (LaTeX command) or another letter
_LETTER_RUN_RE = re.compile(r"(?<![\\A-Za-z])[A-Za-z]+")


def _mark_functions(text):
	def repl(m):
		run = m.group(0)
		nxt = text[m.end():m.end() + 1]
		if run in _FUNCTIONS:
			return "\\" + run + " "
		# A function name after other letters (e.g. icos x) counts only if followed by a space or a script
		if nxt in (" ", "^", "_"):
			for f in _FUNCTIONS:
				if run.endswith(f) and len(run) > len(f):
					return run[:-len(f)] + "\\" + f + " "
		return run
	return _LETTER_RUN_RE.sub(repl, text)


class Nemeth2LaTeXTranslator:
	def __init__(self, lexer="contextual", parser="lalr", **kwargs):
		self.transformer = Nemeth2TexTransformer()
		self.parser = Lark(grammar, start='start', parser='earley', lexer='dynamic')
		# self.parser = Lark(grammar, parser=parser, lexer=lexer)
		self.normalizer = LevelNormalizer(data["symbol"])

	def translate(self, data):
		# Leading English letter indicator ⠰ (MathCAT adds it to a single letter, e.g. ⠰⠠⠁): a subscript cannot start an expression, so drop it
		if data.startswith("⠰"):
			data = data[1:]
		data = self.normalizer.normalize(data)
		result = self.transformer.transform(self.parser.parse(data)).strip()
		return _mark_functions(result)
