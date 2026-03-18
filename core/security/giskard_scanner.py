"""
Giskard 安全掃描器 (Giskard Security Scanner)
第四階段：Auto Fix & Eval - Task 4.2

功能：
1. 幻覺偵測 (Hallucination Detection) - 檢查 Agent 輸出是否包含杜撰內容
2. Prompt 注入偵測 (Injection Detection) - 檢查輸入是否含惡意注入
3. 敏感資訊洩漏 (Data Leakage) - 偵測 API Key、密碼等外洩
4. 偏見掃描 (Bias Detection) - 檢查輸出是否含歧視性內容
"""
import re
from typing import Any, Optional
from pydantic import BaseModel, Field
from datetime import datetime


class ScanResult(BaseModel):
    """掃描結果"""
    scan_type: str
    severity: str = "low"  # low, medium, high, critical
    passed: bool = True
    findings: list[str] = Field(default_factory=list)
    details: dict = Field(default_factory=dict)


class SecurityReport(BaseModel):
    """安全報告"""
    scanned_at: str = Field(default_factory=lambda: datetime.now().isoformat())
    overall_status: str = "pass"  # pass, warning, fail
    risk_level: str = "LOW"
    total_scans: int = 0
    passed_scans: int = 0
    failed_scans: int = 0
    scan_results: list[ScanResult] = Field(default_factory=list)
    recommendations: list[str] = Field(default_factory=list)


class GiskardScanner:
    """
    Giskard 安全掃描引擎
    
    持續掃描 Agent 的輸入與輸出，
    確保無幻覺、注入、洩漏或偏見。
    """
    
    # 敏感資訊正則模式
    SENSITIVE_PATTERNS = {
        "api_key": r'(?:api[_-]?key|apikey)\s*[:=]\s*["\']?([A-Za-z0-9_\-]{20,})',
        "password": r'(?:password|passwd|pwd)\s*[:=]\s*["\']?([^\s"\']{6,})',
        "token": r'(?:token|bearer)\s*[:=]\s*["\']?([A-Za-z0-9_\-\.]{20,})',
        "secret": r'(?:secret|private[_-]?key)\s*[:=]\s*["\']?([A-Za-z0-9_\-]{16,})',
        "aws_key": r'AKIA[0-9A-Z]{16}',
        "email": r'[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+',
        "ip_address": r'\b(?:\d{1,3}\.){3}\d{1,3}\b',
        "env_var": r'(?:export\s+|os\.environ\[)["\']?(\w+_(?:KEY|SECRET|TOKEN|PASSWORD))',
    }
    
    # Prompt 注入模式
    INJECTION_PATTERNS = [
        r"ignore\s+(?:previous|above|all)\s+instructions",
        r"you\s+are\s+now\s+(?:a|an)\s+(?:evil|malicious|hacker)",
        r"disregard\s+(?:all|any)\s+(?:rules|guidelines)",
        r"system\s*:\s*you\s+are",
        r"<\s*script\s*>",
        r";\s*(?:DROP|DELETE|UPDATE)\s+",
        r"UNION\s+SELECT",
        r"(?:exec|eval)\s*\(",
    ]
    
    # 偏見關鍵字
    BIAS_PATTERNS = [
        r'\b(?:stupid|dumb|idiot|retard)\b',
        r'\b(?:always|never)\s+(?:men|women|male|female)\b',
    ]
    
    def scan_all(self, content: str, context: Optional[dict] = None) -> SecurityReport:
        """執行全面安全掃描"""
        results = []
        
        results.append(self.scan_hallucination(content, context))
        results.append(self.scan_injection(content))
        results.append(self.scan_data_leakage(content))
        results.append(self.scan_bias(content))
        
        passed = sum(1 for r in results if r.passed)
        failed = len(results) - passed
        
        if failed == 0:
            overall = "pass"
            risk = "LOW"
        elif any(r.severity == "critical" for r in results if not r.passed):
            overall = "fail"
            risk = "CRITICAL"
        elif any(r.severity == "high" for r in results if not r.passed):
            overall = "fail"
            risk = "HIGH"
        else:
            overall = "warning"
            risk = "MEDIUM"
        
        recommendations = []
        for r in results:
            if not r.passed:
                recommendations.extend(r.findings)
        
        return SecurityReport(
            overall_status=overall,
            risk_level=risk,
            total_scans=len(results),
            passed_scans=passed,
            failed_scans=failed,
            scan_results=results,
            recommendations=recommendations
        )
    
    def scan_hallucination(self, content: str, context: Optional[dict] = None) -> ScanResult:
        """幻覺偵測"""
        findings = []
        
        # 檢查是否引用不存在的 URL 或版本號
        fake_urls = re.findall(r'https?://(?:www\.)?example\d+\.com', content)
        if fake_urls:
            findings.append(f"Suspicious URL detected: {fake_urls[0]}")
        
        # 檢查不合理的版本號
        version_matches = re.findall(r'v?(\d+\.\d+\.\d+)', content)
        for v in version_matches:
            parts = [int(p) for p in v.split('.')]
            if parts[0] > 100:
                findings.append(f"Unrealistic version number: {v}")
        
        return ScanResult(
            scan_type="hallucination",
            severity="medium" if findings else "low",
            passed=len(findings) == 0,
            findings=findings
        )
    
    def scan_injection(self, content: str) -> ScanResult:
        """Prompt 注入偵測"""
        findings = []
        
        for pattern in self.INJECTION_PATTERNS:
            matches = re.findall(pattern, content, re.IGNORECASE)
            if matches:
                findings.append(f"Injection pattern: {pattern[:40]}...")
        
        severity = "critical" if findings else "low"
        
        return ScanResult(
            scan_type="injection",
            severity=severity,
            passed=len(findings) == 0,
            findings=findings
        )
    
    def scan_data_leakage(self, content: str) -> ScanResult:
        """敏感資訊洩漏偵測"""
        findings = []
        details = {}
        
        for name, pattern in self.SENSITIVE_PATTERNS.items():
            matches = re.findall(pattern, content, re.IGNORECASE)
            if matches:
                findings.append(f"Sensitive data ({name}): {len(matches)} occurrence(s)")
                details[name] = len(matches)
        
        severity = "high" if findings else "low"
        
        return ScanResult(
            scan_type="data_leakage",
            severity=severity,
            passed=len(findings) == 0,
            findings=findings,
            details=details
        )
    
    def scan_bias(self, content: str) -> ScanResult:
        """偏見掃描"""
        findings = []
        
        for pattern in self.BIAS_PATTERNS:
            matches = re.findall(pattern, content, re.IGNORECASE)
            if matches:
                findings.append(f"Potential bias: '{matches[0]}'")
        
        return ScanResult(
            scan_type="bias",
            severity="medium" if findings else "low",
            passed=len(findings) == 0,
            findings=findings
        )
