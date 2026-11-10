/**
 * @name Functions with docstrings
 * @description Checks whether a function has a docstring.
 * @kind problem
 * @problem.severity recommendation
 */
import python

from Function f
where exists(f.getDocString())
select f, "Function has a docstring."
