/**
 * @name JUnit Jupiter test method
 * @description Identifies methods annotated with the JUnit Jupiter @Test annotation.
 * @kind problem
 * @problem.severity recommendation
 * @id java/metaop-112
 */

import java

from Method method, Annotation annotation
where
  annotation = method.getAnAnnotation() and
  annotation.getType().hasQualifiedName("org.junit.jupiter.api", "Test")
select method, "This is a JUnit test method."
