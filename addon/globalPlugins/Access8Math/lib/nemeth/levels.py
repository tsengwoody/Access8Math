"""Normalize Nemeth script levels before parsing.

Based on BANA, Nemeth Braille Code for Mathematics and Science Notation, 2022, Section 14:

	§14.3/14.4 Level indicators are absolute: ⠘ first-level superscript, ⠰ first-level subscript,
	           ⠘⠘ superscript of a superscript, ⠘⠰ subscript of a superscript, ⠰⠘ superscript of a
	           subscript, ⠰⠰ subscript of a subscript, ...; ⠐ returns to the baseline.
	§14.6      Numeric subscript without indicator: a baseline letter (optionally primed) or an
	           abbreviated function name followed directly by digits,
	           e.g. ⠭⠂ = x₁, ⠇⠕⠛⠆ = log₂, ⠭⠂⠨⠆ = x₁.₂, ⠭⠄⠂ = x′₁.
	§14.7      The contracted comma ⠪ inside a script keeps the level (x_{i,j} = ⠭⠰⠊⠪⠚).
	§14.8.2    An ordinary comma (⠠ followed by a space) and the punctuation indicator ⠸⠲ return to
	           the baseline; a comma inside a number keeps the level.
	§14.8.3    A space returns to the baseline.
	§14.8.4    A space after an abbreviated function name keeps the level of the function; if the
	           function has a script, the space returns to the level of the function
	           (e.g. a^{log_a b} = ⠁⠘⠇⠕⠛⠘⠰⠁⠀⠃, b is still in the superscript).
	§14.8.7    A space after a comparison sign keeps the level (∫_{u=a} = ⠮⠰⠥⠀⠰⠨⠅⠀⠁).
	§14.10.1   No ⠐ is needed after a numeric subscript written without an indicator.
	§14.11     With both a subscript and a superscript, the subscript comes first
	           (x_a^n = ⠭⠰⠁⠘⠝, x₁² = ⠭⠂⠘⠆).

Scripts are rewritten as pairs of private-use characters, so the grammar only has to match
paired markers and no longer has to guess where a superscript ends.
Multi-cell symbols containing ⠘⠰⠐ (arrows, ℓ, ⌈⌉, ...) are kept as a whole.

Not handled yet (rare in high school): §14.8.5 spaces in long numbers, §14.8.6 spaces around
ellipses and long dashes, §14.8.4 spaces after shape symbols, §14.5 left scripts.
"""

SUP_O = ""
SUP_C = ""
SUB_O = ""
SUB_C = ""
SCRIPT_COMMA = ""  # §14.7 contracted comma

LEVEL_CHARS = {"⠘": "sup", "⠰": "sub"}
BASELINE = "⠐"
SPACE = "⠀"
COMMA = "⠠"
CONTRACTED_COMMA = "⠪"
PRIME = "⠄"
DECIMAL = "⠨"
PUNCT_INDICATOR = "⠸⠲"

LETTERS = set("⠁⠃⠉⠙⠑⠋⠛⠓⠊⠚⠅⠇⠍⠝⠕⠏⠟⠗⠎⠞⠥⠧⠺⠭⠽⠵")
DIGITS = set("⠴⠂⠆⠒⠲⠢⠖⠶⠦⠔")

# Abbreviated function names (longer first)
FUNCTIONS = [
	"⠁⠗⠉⠎⠊⠝", "⠁⠗⠉⠉⠕⠎", "⠁⠗⠉⠞⠁⠝",  # arcsin arccos arctan
	"⠎⠊⠝⠓", "⠉⠕⠎⠓", "⠞⠁⠝⠓",  # sinh cosh tanh
	"⠎⠊⠝", "⠉⠕⠎", "⠞⠁⠝", "⠉⠕⠞", "⠎⠑⠉", "⠉⠎⠉",
	"⠇⠕⠛", "⠑⠭⠏", "⠇⠊⠍", "⠍⠁⠭", "⠍⠊⠝", "⠙⠑⠞",
	"⠇⠝",
]

# Paired structures: opener -> (middle symbols..., closer). When the writer omits ⠐, scripts opened
# inside the structure are closed at its end (§14.9.1 requires an indicator there; this is error tolerance).
OPENERS = {
	"⠷": ("⠾",), "⠹": ("⠌", "⠼"), "⠜": ("⠻",),
}


def _build_opaque(symbols):
	"""Multi-cell symbols containing level characters; kept as a whole."""
	result = []
	for s in symbols:
		core = s.strip(SPACE)
		if len(core) >= 2 and any(c in core for c in "⠘⠰⠐"):
			result.append(core)
	return sorted(set(result), key=len, reverse=True)


def _build_comparisons(symbols):
	"""Symbols in the A8M symbol table with spaces on both sides are comparison signs (= < > ≠ ≤ ≥ ≈ → ...)."""
	return {s.strip(SPACE) for s in symbols if len(s) > 2 and s.startswith(SPACE) and s.endswith(SPACE)}


class LevelNormalizer:
	def __init__(self, symbols=()):
		self.opaque = _build_opaque(symbols)
		self.comparisons = _build_comparisons(symbols)

	def _match_opaque(self, s, i, at_script):
		for sym in self.opaque:
			if s.startswith(sym, i):
				first = sym[0]
				# Symbols starting with ⠘ or ⠰ (⋰, ⋱, ∷) are symbols only after a space or at the start; otherwise level indicators
				if first in LEVEL_CHARS and not (i == 0 or s[i - 1] == SPACE):
					continue
				# Inside a script, a leading ⠐ means return to the baseline
				if first == BASELINE and at_script:
					continue
				return sym
		return None

	@staticmethod
	def _function_at(s, i):
		after_letter = i > 0 and s[i - 1] in LETTERS
		for f in FUNCTIONS:
			if s.startswith(f, i):
				j = i + len(f)
				if j < len(s) and s[j] in LETTERS:
					continue
				# Right after a letter (e.g. icos x), it is a function name only if followed by a space, a level
				# indicator or a numeric subscript, so ordinary letter runs are not taken as functions
				if after_letter and not (j < len(s) and (s[j] == SPACE or s[j] in LEVEL_CHARS or s[j] in DIGITS)):
					continue
				return f
		return None

	def _after_comparison(self, s, i):
		"""Whether the space at position i follows a comparison sign (possibly with level indicators). §14.8.7"""
		p = i - 1
		while p >= 0 and s[p] != SPACE:
			p -= 1
		token = s[p + 1:i].lstrip("⠘⠰⠐")
		return token in self.comparisons

	@staticmethod
	def _numeric_subscript_at(s, i):
		"""§14.6: a baseline letter (optionally primed) followed directly by digits. Returns the end of the numeric subscript, or None."""
		n = len(s)

		def decimal_at(k):
			# ⠨⠂ is also ">": students often omit the spaces around comparison signs, so it is not taken as decimal point + 1
			return s[k] == DECIMAL and k + 1 < n and s[k + 1] in DIGITS and s[k + 1] != "⠂"

		starts_number = s[i] in DIGITS or decimal_at(i)
		if not starts_number or i == 0:
			return None
		p = i - 1
		while p >= 0 and s[p] == PRIME:
			p -= 1
		if p < 0 or s[p] not in LETTERS:
			return None
		# A letter after an arrow or shape prefix is part of that symbol
		if p > 0 and s[p - 1] in "⠫⠈⠸":
			return None
		j = i
		while j < n:
			if s[j] in DIGITS:
				j += 1
			elif decimal_at(j) or (s[j] == COMMA and j + 1 < n and s[j + 1] in DIGITS):
				j += 2  # decimal point, comma inside a number
			else:
				break
		return j

	def normalize(self, s):
		out = []
		stack = []  # open scripts, e.g. ["sup", "sub"]
		groups = []  # structure stack: (closers, stack depth at the opener)
		func_level = None  # level of the function name just read (list)
		func_depth_base = None
		numeric_sub_end = -1  # end of the last numeric subscript without indicator
		i, n = 0, len(s)

		def set_level(path):
			# close down to the common prefix, then open the new levels
			k = 0
			while k < len(stack) and k < len(path) and stack[k] == path[k]:
				k += 1
			while len(stack) > k:
				t = stack.pop()
				out.append(SUP_C if t == "sup" else SUB_C)
			for t in path[k:]:
				stack.append(t)
				out.append(SUP_O if t == "sup" else SUB_O)

		def close_to(depth):
			while len(stack) > depth:
				t = stack.pop()
				out.append(SUP_C if t == "sup" else SUB_C)

		while i < n:
			c = s[i]

			sym = self._match_opaque(s, i, bool(stack))
			if sym:
				out.append(sym)
				i += len(sym)
				func_level = None
				continue

			# Level indicator: a run of ⠘⠰ is an absolute path (§14.4)
			if c in LEVEL_CHARS:
				j = i
				path = []
				while j < n and s[j] in LEVEL_CHARS:
					path.append(LEVEL_CHARS[s[j]])
					j += 1
				# An indicator followed by a space or the end is not a real script; keep it as is
				if j >= n or s[j] == SPACE:
					out.append(s[i:j])
					i = j
					continue
				set_level(path)
				i = j
				continue

			# ⠐ inside a script returns to the baseline (§14.8.1); right after a numeric subscript without
			# indicator it does too (§14.11.2 x1"~2), so drop it. Other baseline ⠐ go to the grammar (modifiers etc.)
			if c == BASELINE and (stack or i == numeric_sub_end):
				set_level([])
				func_level = None
				i += 1
				continue

			# Space (§14.8.3, 14.8.4, 14.8.7)
			if c == SPACE:
				# A space followed by an indicator restating the same level: both sides stay in the same script
				# (§14.8.3, e.g. the "=" in e~sin x ~.k a is still in the superscript). Switch directly to that level.
				j = i
				while j < n and s[j] == SPACE:
					j += 1
				path = []
				k = j
				while k < n and s[k] in LEVEL_CHARS:
					path.append(LEVEL_CHARS[s[k]])
					k += 1
				if stack and path and path[0] == stack[0] and k < n and s[k] != SPACE:
					set_level(path)
					out.append(s[i:j])
					i = k
					func_level = None
					continue
				if func_level is not None:
					set_level(func_level)
				elif stack and self._after_comparison(s, i):
					pass
				else:
					set_level([])
				func_level = None
				out.append(c)
				i += 1
				continue

			if stack:
				# Ordinary comma followed by a space, punctuation indicator: back to the baseline (§14.8.2)
				if c == COMMA and (i + 1 >= n or s[i + 1] == SPACE):
					set_level([])
					out.append(c)
					i += 1
					continue
				if s.startswith(PUNCT_INDICATOR, i):
					set_level([])
					out.append(PUNCT_INDICATOR)
					i += len(PUNCT_INDICATOR)
					continue
				# Contracted comma keeps the level (§14.7)
				if c == CONTRACTED_COMMA:
					out.append(SCRIPT_COMMA)
					i += 1
					continue

			# Function name
			f = self._function_at(s, i)
			if f:
				out.append(f)
				i += len(f)
				func_level = list(stack)
				func_depth_base = len(stack)
				continue

			# Numeric subscript without indicator (§14.6, baseline letters only)
			if not stack:
				j = self._numeric_subscript_at(s, i)
				if j is not None:
					out.append(SUB_O + s[i:j] + SUB_C)
					i = j
					numeric_sub_end = j
					continue

			# Structures: close scripts opened inside when the structure ends
			if groups and c in groups[-1][0]:
				closers, depth = groups[-1]
				close_to(depth)
				if c == closers[-1]:
					groups.pop()
				out.append(c)
				i += 1
				if func_level is not None and len(stack) < len(func_level):
					func_level = None
				continue
			if c in OPENERS:
				groups.append((OPENERS[c], len(stack)))
				out.append(c)
				i += 1
				continue

			out.append(c)
			i += 1
			# Something other than a script followed the function name, so a later space is no longer "after the function"
			if func_level is not None and len(stack) == func_depth_base:
				func_level = None

		set_level([])
		return "".join(out)
