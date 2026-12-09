/**
 * @name Unterminated switch case
 * @description A switch case that can fall through to the next case without an intentional fallthrough comment.
 * @kind problem
 * @problem.severity warning
 * @precision low
 * @id java/metaop-260
 * @tags reliability
 *       readability
 *       external/cwe/cwe-484
 */

import java

/**
 * A case falls through when the statement immediately before the next case
 * is not a statement that terminates control flow from the current case.
 */
predicate mayDropThroughWithoutComment(SwitchStmt switch, Stmt switchCase) {
  exists(int caseIx, SwitchCase next, int nextCaseStmtIx, Stmt lastInCase |
    switch.getCase(caseIx) = switchCase and
    switch.getCase(caseIx + 1) = next and
    switch.getStmt(nextCaseStmtIx) = next and
    switch.getStmt(nextCaseStmtIx - 1) = lastInCase and
    lastInCase != switchCase and
    not lastInCase instanceof BreakStmt and
    not lastInCase instanceof ReturnStmt and
    not lastInCase instanceof ThrowStmt and
    not fallThroughCommented(next)
  )
}

private predicate fallThroughCommented(Stmt case) {
  exists(Location loc |
    loc = case.getLocation() and
    loc.getStartLine() = fallThroughCommentedLine(loc.getFile())
  )
}

private int fallThroughCommentedLine(File f) {
  exists(Location loc, JavadocText text |
    loc.getFile() = f and
    text.getLocation() = loc and
    text.getText().toLowerCase().regexpMatch(".*falls?[ -]?(through|thru).*") and
    result = loc.getStartLine() + 1
  )
  or
  exists(int mid |
    mid = fallThroughCommentedLine(f) and
    not stmtLine(f) = mid and
    mid < max(stmtLine(f)) and
    result = mid + 1
  )
}

private int stmtLine(File f) {
  exists(Stmt s, Location loc |
    s.getLocation() = loc and
    loc.getFile() = f and
    loc.getStartLine() = result
  )
}

from SwitchStmt s, Stmt c
where
  c = s.getACase() and
  not s.(Annotatable).suppressesWarningsAbout("fallthrough") and
  mayDropThroughWithoutComment(s, c)
select c,
  "Switch case may fall through to the next case. Use a break or return to terminate this case."

