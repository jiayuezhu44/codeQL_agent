/**
 * Use the Python points-to analysis to report inferred runtime values.
 */
import python
import semmle.python.pointsto.PointsTo
import semmle.python.objects.ObjectInternal

from Expr e, ObjectInternal v
where exists(ControlFlowNode f |
  e.getAFlowNode() = f and
  PointsTo::pointsTo(f, _, v, _)
)
select e, "Use CodeQL Python type/points-to analysis to obtain inferred runtime/type information."
