/**
 * @name Method participates in a recursion cycle
 * @description Checks whether a method can reach itself through method calls.
 * @kind problem
 * @id java/recursion-cycle
 * @problem.severity warning
 */
import java

from Callable method
where method.polyCalls+(method)
select method, "This method participates in a recursion cycle."
