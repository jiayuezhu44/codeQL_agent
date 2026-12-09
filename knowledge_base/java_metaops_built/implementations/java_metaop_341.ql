/**
 * @name String literal has value abc
 * @description Finds string literals whose contents are exactly "abc".
 * @kind problem
 * @id java/metaop-341
 * @problem.severity warning
 */

import java

from StringLiteral literal
where literal.getValue() = "abc"
select literal, "String literal has value abc."
