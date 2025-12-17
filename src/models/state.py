from typing import List, Optional, Literal, Dict, Any
from pydantic import BaseModel, Field
from datetime import datetime

class TestState(BaseModel):
    """Comprehensive state management for multi-agent QA workflow"""
    # Test Definition
    test_name: str
    test_description: str
    test_id: str = Field(default_factory=lambda: datetime.now().strftime("%Y%m%d_%H%M%S"))
    
    # Planning 
    plan: List[str] = Field(default_factory=list)  # Changed from List[PlannerStep] to List[str]
    plan_attempts: int = 0
    planning_metadata: Dict[str, Any] = Field(default_factory=dict)
    
    # Execution 
    execution_log: List[str] = Field(default_factory=list)
    screenshot_path: Optional[str] = None
    screenshot_history: List[str] = Field(default_factory=list)
    current_step_index: int = 0
    
    # Error Tracking
    last_error: Optional[str] = None
    error_history: List[Dict[str, str]] = Field(default_factory=list)
    
    # Results
    verdict: Optional[Literal["PASS", "FAIL", "SKIP"]] = None
    failure_type: Optional[str] = None
    confidence_score: float = 0.0
    
    # Retry/Replan Logic
    retries: int = 0
    max_retries: int = 2
    replan_reason: Optional[str] = None
    
    started_at: datetime = Field(default_factory=datetime.now)
    completed_at: Optional[datetime] = None
    
    device_info: Dict[str, str] = Field(default_factory=lambda: {
        "platform": "android",
        "app": "obsidian",
        "version": "unknown"
    })
    
    class Config:
        arbitrary_types_allowed = True
    
    def add_log(self, message: str, level: str = "INFO"):
        """Structured logging with timestamps"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.execution_log.append(f"[{timestamp}] [{level}] {message}")
    
    def record_error(self, error: str, step_index: int):
        """Track errors with context"""
        self.last_error = error
        self.error_history.append({
            "error": error,
            "step_index": step_index,
            "timestamp": datetime.now().isoformat()
        })
    
    def add_screenshot(self, path: str):
        """Track screenshot history"""
        self.screenshot_path = path
        self.screenshot_history.append(path)
    
    def should_retry(self) -> bool:
        """Determine if retry/replan is warranted"""
        return (
            self.last_error is not None 
            and self.retries < self.max_retries
        )
    
    def complete(self):
        """Finalize test execution"""
        self.completed_at = datetime.now()
    
    def get_context_for_llm(self) -> str:
        """Generate rich context string for LLM prompts"""
        return f"""
            Test Context:
            - Name: {self.test_name}
            - Description: {self.test_description}
            - Attempts: {self.plan_attempts}
            - Retries: {self.retries}/{self.max_retries}
            - Device: {self.device_info['platform']} - {self.device_info['app']}

            Current State:
            - Steps executed: {self.current_step_index}/{len(self.plan)}
            - Last error: {self.last_error or 'None'}
            - Screenshots: {len(self.screenshot_history)}

            Execution Log:
            {chr(10).join(self.execution_log[-10:])}  # Last 10 entries
            """
    
    def to_report(self) -> str:
        """Generate human-readable test report"""
        duration = (
            (self.completed_at - self.started_at).total_seconds()
            if self.completed_at else 0
        )
        
        return f"""
            {'='*60}
            TEST REPORT: {self.test_name}
            {'='*60}
            Status: {self.verdict or 'IN PROGRESS'}
            Duration: {duration:.2f}s
            Confidence: {self.confidence_score:.2%}

            Description:
            {self.test_description}

            Plan ({len(self.plan)} steps):
            {self._format_plan()}

            Execution Log:
            {chr(10).join('  ' + log for log in self.execution_log)}

            {self._format_errors()}

            Screenshots: {len(self.screenshot_history)}
            {'='*60}
            """
    
    def _format_plan(self) -> str:
        if not self.plan:
            return "  No plan generated"
        return "\n".join(f"  {i+1}. {step}" for i, step in enumerate(self.plan))
    
    def _format_errors(self) -> str:
        if not self.error_history:
            return ""
        
        errors = "\n".join(
            f"  - Step {e['step_index']}: {e['error']}"
            for e in self.error_history
        )
        return f"Errors:\n{errors}"