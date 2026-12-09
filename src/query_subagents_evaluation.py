#!/usr/bin/env python3

import asyncio
import os
import json
import logging
import re
import signal
from pathlib import Path
from typing import Dict, Optional
from dataclasses import dataclass
try:
    from .config import CODEQL_PATH
    from .evaluation import RuleQueryEvaluator
except ImportError:
    from config import CODEQL_PATH
    from evaluation import RuleQueryEvaluator

@dataclass
class QueryResult:
    """Container for query execution results"""
    query_path: str
    database_path: str
    database_type: str  # Output label; the single-database workflow uses "source".
    bqrs_path: str
    csv_path: str
    sarif_path: str  # Added for evaluation
    success: bool
    error: Optional[str] = None
    num_results: int = 0


class QueryExecutionSubagent:
    """Execute a CodeQL query on one database and generate result files"""
    
    def __init__(self, logger: Optional[logging.Logger] = None):
        self.logger = logger or logging.getLogger(__name__)
        self.codeql_path = CODEQL_PATH
    
    async def run_query_on_database(
        self, 
        query_path: str, 
        database_path: str, 
        database_type: str,
        iteration_number: int = 1,
        output_dir: Optional[str] = None
    ) -> QueryResult:
        """Run a single CodeQL query on a database and generate both CSV and SARIF results"""
        
        if output_dir is None:
            output_dir = os.path.dirname(query_path) or "."
        
        # Create unique output file names with iteration number
        base_name = f"{Path(query_path).stem}_{database_type}"
        if iteration_number > 1:
            base_name += f"_iter_{iteration_number}"
        
        bqrs_path = os.path.join(output_dir, f"{base_name}_results.bqrs")
        csv_path = os.path.join(output_dir, f"{base_name}_results.csv")
        sarif_path = os.path.join(output_dir, f"{base_name}_results.sarif")
        
        try:
            self.logger.info(f"Running query on {database_type} database")
            
            # Step 1: Run CodeQL query to generate BQRS
            await self._run_codeql_query(query_path, database_path, bqrs_path)
            
            # Step 2: Decode BQRS to CSV
            await self._decode_bqrs_to_csv(bqrs_path, csv_path)
            
            # Step 3: Generate SARIF for detailed evaluation
            await self._generate_sarif(query_path, database_path, sarif_path)
            
            # Step 4: Count results
            num_results = self._count_csv_results(csv_path)
            
            # Step 5: Clean database cache to prevent lock issues
            await self._cleanup_database_cache(database_path)
            
            self.logger.info(f"{database_type} DB: {num_results} results (cache cleaned)")
            
            return QueryResult(
                query_path=query_path,
                database_path=database_path,
                database_type=database_type,
                bqrs_path=bqrs_path,
                csv_path=csv_path,
                sarif_path=sarif_path,
                success=True,
                num_results=num_results,
            )
            
        except Exception as e:
            self.logger.error(f"Query failed on {database_type}: {e}")
            
            return QueryResult(
                query_path=query_path,
                database_path=database_path,
                database_type=database_type,
                bqrs_path=bqrs_path,
                csv_path=csv_path,
                sarif_path=sarif_path,
                success=False,
                error=str(e)
            )
    
    async def _run_codeql_query(self, query_path: str, database_path: str, output_path: str):
        """Execute CodeQL query and save results to BQRS"""
        cmd = [
            self.codeql_path, "query", "run",
            "--database", database_path,
            "--output", output_path,
            "--", query_path
        ]
        
        process = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        
        stdout, stderr = await process.communicate()
        
        if process.returncode != 0:
            raise RuntimeError(f"CodeQL query failed: {stderr.decode()}")
    
    async def _decode_bqrs_to_csv(self, bqrs_path: str, csv_path: str):
        """Decode BQRS file to CSV format"""
        cmd = [
            self.codeql_path, "bqrs", "decode",
            "--format=csv",
            f"--output={csv_path}",
            bqrs_path
        ]
        
        process = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        
        stdout, stderr = await process.communicate()
        
        if process.returncode != 0:
            raise RuntimeError(f"BQRS decode failed: {stderr.decode()}")
    
    async def _generate_sarif(self, query_path: str, database_path: str, sarif_path: str):
        """Generate SARIF output using database analyze"""
        self.logger.info("Generating SARIF format")
        cmd = [
            self.codeql_path, "database", "analyze",
            database_path,
            query_path,
            "--format=sarif-latest",
            "--output", sarif_path,
            "--rerun"
        ]
        
        self.logger.info(f"Generating SARIF: {' '.join(cmd)}")
        
        process = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        
        stdout, stderr = await process.communicate()
        stdout_str = stdout.decode() if stdout else ""
        stderr_str = stderr.decode() if stderr else ""
        
        if process.returncode != 0:
            self.logger.error(f"SARIF generation failed with return code {process.returncode}")
            self.logger.error(f"STDOUT: {stdout_str}")
            self.logger.error(f"STDERR: {stderr_str}")
            raise RuntimeError(
                f"SARIF generation failed (exit {process.returncode}): "
                f"{stderr_str or stdout_str}"
            )
        else:
            self.logger.info(f"SARIF generation successful: {sarif_path}")
            if os.path.exists(sarif_path):
                self.logger.info(f"SARIF file size: {os.path.getsize(sarif_path)} bytes")
            else:
                raise RuntimeError(f"SARIF file was not created despite success: {sarif_path}")
    
    def _count_csv_results(self, csv_path: str) -> int:
        """Count results in CSV file"""
        try:
            if not os.path.exists(csv_path) or os.path.getsize(csv_path) == 0:
                return 0
            
            with open(csv_path, 'r', encoding="utf-8") as f:
                # Count lines minus header
                lines = f.readlines()
                return max(0, len(lines) - 1)
                
        except Exception as e:
            self.logger.error(f"Failed to count CSV results: {e}")
            return 0
    
    async def _cleanup_database_cache(self, database_path: str):
        """Clean database cache to prevent locking issues"""
        try:
            cmd = [
                self.codeql_path, "database", "cleanup",
                database_path,
                "--cache-cleanup=clear"
            ]
            
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            stdout, stderr = await process.communicate()
            
            if process.returncode != 0:
                self.logger.warning(f"Database cleanup warning: {stderr.decode()}")
            else:
                self.logger.debug(f"Successfully cleaned database cache: {database_path}")
                
        except Exception as e:
            self.logger.warning(f"Failed to cleanup database cache: {e}")


class CompilationSubagent:
    """Subagent for compiling queries and providing real-time feedback"""
    
    def __init__(self, logger: Optional[logging.Logger] = None):
        self.logger = logger or logging.getLogger(__name__)
        self.codeql_path = CODEQL_PATH
    
    async def compile_query(self, query_path: str, timeout_seconds: Optional[float] = None) -> Dict:
        """Compile a CodeQL query and return compilation results"""
        try:
            self.logger.info(f"Compiling query: {query_path}")
            
            cmd = [
                self.codeql_path, "query", "compile",
                query_path
            ]
            
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                start_new_session=timeout_seconds is not None and os.name != "nt",
            )
            
            communication = asyncio.create_task(process.communicate())
            try:
                stdout, stderr = await asyncio.wait_for(
                    asyncio.shield(communication), timeout=timeout_seconds)
            except asyncio.TimeoutError:
                if os.name == "nt":
                    killer = await asyncio.create_subprocess_exec(
                        "taskkill", "/PID", str(process.pid), "/T", "/F",
                        stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL)
                    await killer.wait()
                else:
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                await communication
                return {"query_path": query_path, "success": False,
                        "timed_out": True, "return_code": process.returncode}
            
            result = {
                "query_path": query_path,
                "success": process.returncode == 0,
                "stdout": stdout.decode(),
                "stderr": stderr.decode(),
                "return_code": process.returncode
            }
            
            if result["success"]:
                self.logger.info("Query compiled successfully")
            else:
                self.logger.error(f"Compilation failed: {stderr.decode()}")
            
            return result
            
        except Exception as e:
            self.logger.error(f"Compilation process failed: {e}")
            return {
                "query_path": query_path,
                "success": False,
                "error": str(e),
                "return_code": -1
            }
    
    def summarize_compilation_errors(self, compilation_result: Dict) -> str:
        """Generate concise summary of compilation errors"""
        if compilation_result["success"]:
            return "COMPILATION SUCCESS: Query syntax is valid"
        
        stderr = compilation_result.get("stderr", "")
        
        # Extract common error patterns
        lines = []
        lines.append("COMPILATION FAILED:")
        
        # Parse common CodeQL compilation errors
        if "syntax error" in stderr.lower():
            lines.append("  • Syntax Error: Check brackets, semicolons, keywords")
        
        if "could not resolve" in stderr.lower():
            lines.append("  • Resolution Error: Check imports and class/predicate names")
        
        if "type error" in stderr.lower():
            lines.append("  • Type Error: Check variable types and method signatures")
        
        if "duplicate" in stderr.lower():
            lines.append("  • Duplicate Definition: Check for repeated class/predicate names")
        
        # Extract specific error lines 
        error_lines = [line.strip() for line in stderr.split('\n') if 'error' in line.lower()]
        if error_lines:
            lines.append("  Specific errors:")
            for error_line in error_lines:
                match = re.fullmatch(
                    r"(ERROR:.*?)\s+\((.+\.qll?):(\d+),(\d+)-(\d+)\)",
                    error_line,
                )
                if match:
                    message, path, line, start_col, end_col = match.groups()
                    filename = re.split(r"[/\\]", path)[-1]
                    lines.append(f"    - {message}")
                    lines.append(f"      Location: {filename}:{line},{start_col}-{end_col}")
                else:
                    # Preserve diagnostics with unrecognized location formats in full.
                    lines.append(f"    - {error_line}")
        
        return "\n".join(lines)


# Single-rule execution and evaluation
async def run_query_with_evaluation_results(
    query_path: str,
    database_path: str,
    annotations_path: str,
    rule_id: str,
    iteration_number: int = 1,
    output_dir: Optional[str] = None,
    logger: Optional[logging.Logger] = None
) -> tuple[str, dict, bool]:
    """Run a query on one rule database and evaluate its SARIF output."""
    
    if logger is None:
        logger = logging.getLogger(__name__)
    
    query_result = await QueryExecutionSubagent(logger).run_query_on_database(
        query_path, database_path, "source", iteration_number, output_dir
    )
    if not query_result.success:
        return f"EXECUTION FAILED: {query_result.error}", {}, False

    evaluation = RuleQueryEvaluator(
        annotations_path, rule_id, logger
    ).evaluate_sarif_result(query_result.sarif_path)
    evaluation_dir = output_dir or os.path.dirname(query_path) or "."
    os.makedirs(evaluation_dir, exist_ok=True)
    evaluation_path = os.path.join(
        evaluation_dir, f"evaluation_iter_{iteration_number}.json"
    )
    evaluation_report = {
        "schema_version": 1,
        "rule_id": rule_id,
        "iteration": iteration_number,
        "status": "completed",
        "query_path": query_path,
        "database_path": database_path,
        "sarif_path": query_result.sarif_path,
        "evaluation": evaluation,
    }
    with open(evaluation_path, "w", encoding="utf-8") as evaluation_file:
        json.dump(evaluation_report, evaluation_file, ensure_ascii=False, indent=2)
    evaluation["evaluation_file"] = evaluation_path
    logger.info(f"Saved evaluation result: {evaluation_path}")
    summary = (
        f"## Query Evaluation Summary (Iteration {iteration_number})\n"
        f"Results: {evaluation['num_results']}\n"
        f"TP={evaluation['tp']}, FP={evaluation['fp']}, "
        f"FN={evaluation['fn']}, TN={evaluation['tn']}\n"
        f"Evaluation: {evaluation_path}"
    )
    return summary, evaluation, True


# Compilation functions
async def compile_query_once(
    query_path: str,
    logger: Optional[logging.Logger] = None
) -> str:
    """Compile query once and return concise summary"""
    
    if logger is None:
        logger = logging.getLogger(__name__)
    
    compiler = CompilationSubagent(logger)
    result = await compiler.compile_query(query_path)
    summary = compiler.summarize_compilation_errors(result)
    
    return summary


if __name__ == "__main__":
    import sys
    
    async def main():
        if len(sys.argv) < 5:
            print("Usage: python query_subagents_evaluation.py <query_path> <database> <annotations.json> <rule_id>")
            sys.exit(1)
        
        query_path = sys.argv[1]
        database_path = sys.argv[2]
        annotations_path = sys.argv[3]
        rule_id = sys.argv[4]
        
        summary, evaluation, success = await run_query_with_evaluation_results(
            query_path, database_path, annotations_path, rule_id
        )
        print(summary)
        print(json.dumps(evaluation, indent=2))
    
    asyncio.run(main())
