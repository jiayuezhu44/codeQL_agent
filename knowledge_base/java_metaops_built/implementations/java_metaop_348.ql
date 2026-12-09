/**
 * @name Get the base of numeric literal
 * @description Identifies integer literals written in hexadecimal notation.
 * @kind problem
 * @problem.severity warning
 * @id java/hex-integer-literal
 */

import java

from IntegerLiteral lit
where lit.toString().matches("0x%") or lit.toString().matches("0X%")
select lit, "Integer literal is written in base 16."
