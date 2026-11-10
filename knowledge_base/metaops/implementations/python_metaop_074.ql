/**
 * @name python_metaop_074_docstring
 * @description Gets the docstring literal for a Python function.
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/python_metaop_074_docstring
 */

import python

from Function f, StringLiteral doc
where doc = f.getDocString()
select f, doc, "Function has this docstring."
