/**
 * @name Annotation declaration package
 * @description Gets the name of the package containing an annotation declaration.
 * @kind problem
 * @id java_metaop_299
 */
import java

from AnnotationType target, Package pkg
where target.getPackage() = pkg and pkg.getName() = "demo"
select target, pkg.getName()
