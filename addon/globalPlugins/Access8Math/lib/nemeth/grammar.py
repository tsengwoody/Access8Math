import os

from .utils import nemeth2symbol_with_priority
from .levels import SUP_O, SUP_C, SUB_O, SUB_C, SCRIPT_COMMA


BASE_DIR = os.path.dirname(__file__)
data_folder = os.path.join(BASE_DIR, "data")

data = {}
for item in ["symbol", "letter", "number"]:
	src = os.path.join(BASE_DIR, data_folder, f"{item}.csv")
	nemeth2symbol = nemeth2symbol_with_priority(src)
	data[item] = sorted(nemeth2symbol.keys(), key=lambda i: len(i), reverse=True)

grammar = r"""
	start: "\b" exp "\b" -> exp
		| exp -> exp
	exp: i exp* -> exp
	i: s -> exp_interm
		| "⠐" exp? "⠣⠫⠪⠒⠒⠕⠻" -> exp_line
		| "⠐" exp? "⠣⠱⠻" -> exp_line_segment
		| "⠐" exp? "⠣⠫⠕⠻" -> exp_ray
		| "⠐" exp? "⠣⠫⠁⠻" -> exp_arc
		| "⠐" exp? "⠣⠫⠒⠒⠈⠕⠻" -> exp_vector
		| "⠷⠠⠉⠰" exp? "⠐⠘" exp? "⠐⠾" -> exp_binom
		| "⠐⠇⠊⠍⠩" exp? "⠀⠫⠕⠀" exp? "⠻" -> exp_limit
		| BPUO "{SUB_O}" exp? "{SUB_C}" "{SUP_O}" exp? "{SUP_C}" -> exp_subsup_symbol
		| s "{SUB_O}" exp? "{SUB_C}" "{SUP_O}" exp? "{SUP_C}" -> exp_subsup
		| s "{SUP_O}" exp? "{SUP_C}" "{SUB_O}" exp? "{SUB_C}" -> exp_supsub
		| s "{SUP_O}" exp? "{SUP_C}" -> exp_sup
		| s "{SUB_O}" exp? "{SUB_C}" -> exp_sub
		| "⠐" s "⠩" exp? "⠣" exp? "⠻" -> exp_underover_symbol
		| "⠐" exp? "⠩" exp? "⠻" -> exp_under
		| "⠐" exp? "⠣" exp? "⠻" -> exp_over
		| "⠐" exp? "⠩" exp? "⠣" s "⠻" -> exp_underover
		| ("⠠")*"⠹" exp? ("⠠")*"⠌" exp? ("⠠")*"⠼" -> exp_frac
		| NUMBER "⠸"("⠠")*"⠹" exp? ("⠠")*"⠌" exp? "⠸"("⠠")*"⠼" -> exp_mixed_number
		| ("⠨")*"⠜" exp? ("⠨")*"⠻" -> exp_sqrt
		| "⠣" exp? "⠜" exp? "⠻" -> exp_root
	s: "⠷" exp "⠩" exp "⠾" -> exp_binom_nemeth
		| "⠷" exp? "⠾" -> exp_parenthesis
		| "⠈⠷" exp? "⠈⠾" -> exp_square_bracket
		| "⠨⠷" exp? "⠨⠾" -> exp_curly_brace
		| OPERAND -> operand
		| "{SCRIPT_COMMA}" -> script_comma
		| _const -> const
	_const: NUMBER
		| EN_LOWERCASE
		| EN_UPPERCASE
		| EN_UPPERCASE_CONTINUE
		| OTHER
	EN_LOWERCASE: /({ens})/
	EN_UPPERCASE: /(⠠({ens}))/
	EN_UPPERCASE_CONTINUE.1: /⠠⠠({ens})+(⠠⠄({ens}))?/
	NUMBER: /⠼?({numbers})+/
	OPERAND: /(⠬|⠤|⠈⠡|⠡|⠨⠌|⠨⠅|⠨⠂|⠐⠅)+/
	OTHER.-1: /({symbols})/
	SPACE: /⠀/
	BPUO: /(⠨⠠⠎|⠮)/
""".format(
	SUP_O=SUP_O, SUP_C=SUP_C, SUB_O=SUB_O, SUB_C=SUB_C, SCRIPT_COMMA=SCRIPT_COMMA,
	ens="|".join(data["letter"]),
	numbers="|".join(data["number"]),
	symbols="|".join(data["symbol"]),
)
