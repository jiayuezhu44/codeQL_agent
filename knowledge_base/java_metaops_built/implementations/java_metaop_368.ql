/**
 * @name Get an overridden source method
 * @description Reports a source method overridden by another source method.
 * @kind problem
 * @id java/metaop/368
 * @problem.severity recommendation
 */
import java

from SrcMethod overriding, SrcMethod overridden
where overriding.getASourceOverriddenMethod() = overridden
select overridden, "This method is overridden by $@.", overriding, "the overriding method"
