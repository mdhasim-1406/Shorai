"""
Code validation utility for ensuring AI-generated JSX components are syntactically correct.
Implements the critical "Code Sanity" protocol using external Node.js validator service.
"""

import httpx
import logging
import re
import asyncio
from typing import Tuple, Optional, Dict, Any

logger = logging.getLogger(__name__)

# External validator service configuration
VALIDATOR_SERVICE_URL = "http://localhost:3001"


async def is_valid_jsx(code: str) -> bool:
    """
    Validates JSX code using external Node.js validator service.
    Falls back to internal validation if service is unavailable.
    
    Args:
        code: The JSX/React component code to validate
        
    Returns:
        True if valid, False otherwise
    """
    try:
        # Try external validator service first
        result = await validate_jsx_external(code)
        if result is not None:
            logger.info(f"JSX validation via external service: {'passed' if result else 'failed'}")
            return result
    except Exception as e:
        logger.warning(f"External validator unavailable: {e}. Using fallback validation.")
    
    # Fallback to internal validation
    return _validate_jsx_internal(code)


async def validate_jsx_external(code: str) -> Optional[bool]:
    """
    Validate JSX using external Node.js service with Babel parser.
    
    Args:
        code: JSX code to validate
        
    Returns:
        True if valid, False if invalid, None if service unavailable
    """
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.post(
                f"{VALIDATOR_SERVICE_URL}/validate",
                json={"code": code}
            )
            
            if response.status_code == 200:
                result = response.json()
                return result.get('valid', False)
            else:
                logger.error(f"Validator service error: {response.status_code}")
                return None
                
    except httpx.TimeoutException:
        logger.warning("Validator service timeout")
        return None
    except httpx.ConnectError:
        logger.warning("Cannot connect to validator service")
        return None
    except Exception as e:
        logger.error(f"Validator service error: {e}")
        return None


async def get_detailed_validation_errors(code: str) -> Optional[Dict[str, Any]]:
    """
    Get detailed validation results from external service.
    
    Args:
        code: JSX code to validate
        
    Returns:
        Detailed validation result or None if service unavailable
    """
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.post(
                f"{VALIDATOR_SERVICE_URL}/validate",
                json={"code": code}
            )
            
            if response.status_code == 200:
                return response.json()
            else:
                return None
                
    except Exception as e:
        logger.error(f"Error getting detailed validation: {e}")
        return None


def _validate_jsx_internal(code: str) -> bool:
    """
    Internal JSX validation fallback when external service is unavailable.
    Uses regex patterns to check for common JSX issues.
    """
    try:
        # Clean the code first
        cleaned_code = _clean_jsx_code(code)
        
        # Check basic React component structure first
        if not _has_basic_component_structure(cleaned_code):
            logger.warning("JSX validation failed: Missing basic component structure")
            return False
        
        # Basic syntax checks
        checks = [
            _check_balanced_braces(cleaned_code),
            _check_jsx_tags(cleaned_code),
            _check_component_structure(cleaned_code),
            _check_imports_and_exports(cleaned_code)
        ]
        
        all_passed = all(checks)
        if all_passed:
            logger.info("JSX validation passed using internal fallback method")
        else:
            logger.warning("JSX validation failed using internal fallback method")
        
        return all_passed
        
    except Exception as e:
        logger.error(f"Internal JSX validation failed: {e}")
        return False


def _has_basic_component_structure(code: str) -> bool:
    """Check if code has basic React component structure."""
    required_patterns = [
        r'import\s+React',  # React import
        r'(const|function)\s+\w+',  # Component declaration
        r'return\s*\(',  # Return statement
        r'export\s+default'  # Export
    ]
    
    return all(re.search(pattern, code, re.MULTILINE) for pattern in required_patterns)


def _check_balanced_braces(code: str) -> bool:
    """Check if braces, brackets, and parentheses are balanced."""
    stack = []
    pairs = {'(': ')', '[': ']', '{': '}'}
    
    in_string = False
    in_template = False
    escape_next = False
    
    for i, char in enumerate(code):
        if escape_next:
            escape_next = False
            continue
            
        if char == '\\':
            escape_next = True
            continue
            
        if char in ['"', "'"]:
            if not in_template:
                in_string = not in_string
            continue
            
        if char == '`':
            in_template = not in_template
            continue
            
        if in_string or in_template:
            continue
            
        if char in pairs:
            stack.append(char)
        elif char in pairs.values():
            if not stack:
                return False
            if pairs[stack.pop()] != char:
                return False
    
    return len(stack) == 0


def _check_jsx_tags(code: str) -> bool:
    """Check for properly closed JSX tags."""
    # Remove strings and comments to avoid false positives
    cleaned = re.sub(r'["\'].*?["\']', '', code)
    cleaned = re.sub(r'//.*?\n', '\n', cleaned)
    cleaned = re.sub(r'/\*.*?\*/', '', cleaned, flags=re.DOTALL)
    
    # Find JSX tags
    tag_pattern = r'<(\w+)(?:\s[^>]*)?>.*?</\1>|<(\w+)(?:\s[^>]*)?/>'
    jsx_content = re.findall(r'return\s*\((.*?)\);', cleaned, re.DOTALL)
    
    if not jsx_content:
        return False
    
    # Basic check for unclosed tags
    open_tags = re.findall(r'<(\w+)(?:\s[^>]*)?(?<!/)>', jsx_content[0])
    close_tags = re.findall(r'</(\w+)>', jsx_content[0])
    self_closing = re.findall(r'<(\w+)(?:\s[^>]*)?/>', jsx_content[0])
    
    # Remove self-closing tags from open tags
    for tag in self_closing:
        if tag in open_tags:
            open_tags.remove(tag)
    
    return len(open_tags) == len(close_tags)


def _check_component_structure(code: str) -> bool:
    """Check if component has proper structure."""
    patterns = [
        r'import\s+React\s+from\s+["\']react["\']',
        r'(const|function)\s+\w+\s*=|\s+function\s+\w+',
        r'return\s*\(',
        r'export\s+default\s+\w+'
    ]
    
    return all(re.search(pattern, code) for pattern in patterns)


def _check_imports_and_exports(code: str) -> bool:
    """Check for proper imports and exports."""
    has_react_import = bool(re.search(r'import\s+React', code))
    has_export = bool(re.search(r'export\s+default', code))
    
    return has_react_import and has_export


def _clean_jsx_code(code: str) -> str:
    """
    Clean JSX code to improve parsing success rate.
    
    Args:
        code: Raw JSX code string
        
    Returns:
        Cleaned JSX code
    """
    # Remove any markdown code blocks
    if '```' in code:
        lines = code.split('\n')
        start_idx = None
        end_idx = None
        
        for i, line in enumerate(lines):
            if line.strip().startswith('```') and start_idx is None:
                start_idx = i
            elif line.strip().startswith('```') and start_idx is not None:
                end_idx = i
                break
        
        if start_idx is not None and end_idx is not None:
            code = '\n'.join(lines[start_idx + 1:end_idx])
    
    # Remove any leading/trailing whitespace
    code = code.strip()
    
    # Ensure code starts with import or const/function declaration
    if not (code.startswith('import ') or 
            code.startswith('const ') or 
            code.startswith('function ') or
            code.startswith('export ')):
        # If it doesn't start properly, try to find the component start
        import_match = re.search(r'import\s+', code)
        if import_match:
            code = code[import_match.start():]
        else:
            const_match = re.search(r'(const|function|export)\s+', code)
            if const_match:
                code = code[const_match.start():]
    
    return code


def get_validation_errors(code: str) -> Optional[str]:
    """
    Get detailed validation error information for debugging.
    
    Args:
        code: The JSX code to validate
        
    Returns:
        Error message if validation fails, None if valid
    """
    try:
        if asyncio.get_event_loop().is_running():
            # If we're in an async context, we can't run async code directly
            # Return a general error message
            return "Validation requires async context"
        else:
            result = asyncio.run(get_detailed_validation_errors(code))
            if result and not result.get('valid', False):
                return result.get('error', 'Validation failed')
            return None
    except Exception as e:
        return f"Validation error: {str(e)}"


def validate_component_structure(code: str) -> Tuple[bool, str]:
    """
    Validate that the code contains a proper React component structure.
    
    Args:
        code: The React component code
        
    Returns:
        Tuple of (is_valid, error_message)
    """
    code = _clean_jsx_code(code)
    
    # Check for React import
    if 'import React' not in code and 'from \'react\'' not in code:
        return False, "Missing React import statement"
    
    # Check for component declaration
    component_patterns = [
        r'const\s+\w+\s*=\s*\(\)',
        r'function\s+\w+\s*\(',
        r'export\s+default\s+function\s+\w+',
        r'const\s+\w+\s*=\s*\(\)\s*=>'
    ]
    
    has_component = any(re.search(pattern, code) for pattern in component_patterns)
    if not has_component:
        return False, "No valid React component declaration found"
    
    # Check for export statement
    if 'export default' not in code:
        return False, "Missing default export statement"
    
    # Check for return statement with JSX
    if 'return (' not in code and 'return<' not in code and 'return ' not in code:
        return False, "Component missing return statement"
    
    # Validate JSX syntax
    if not is_valid_jsx(code):
        error = get_validation_errors(code)
        return False, f"JSX syntax error: {error}"
    
    return True, "Component structure is valid"


def extract_component_from_response(response: str) -> str:
    """
    Extract clean React component code from AI response.
    
    Args:
        response: Raw AI response containing React component
        
    Returns:
        Cleaned component code
    """
    # Remove any explanatory text before/after code
    lines = response.split('\n')
    
    # Find code block boundaries
    start_idx = 0
    end_idx = len(lines)
    
    for i, line in enumerate(lines):
        if ('import React' in line or 
            'const ' in line and '=' in line or
            'function ' in line and '(' in line):
            start_idx = i
            break
    
    for i in range(len(lines) - 1, start_idx, -1):
        if ('export default' in lines[i] or
            '};' in lines[i] or
            '})' in lines[i]):
            end_idx = i + 1
            break
    
    extracted_code = '\n'.join(lines[start_idx:end_idx])
    return _clean_jsx_code(extracted_code)


# Test function for validation
def test_validator():
    """Test the validator with sample JSX code."""
    
    # Valid JSX
    valid_jsx = """
import React from 'react';

const TestComponent = () => {
    return (
        <div className="test">
            <h1>Hello World</h1>
        </div>
    );
};

export default TestComponent;
"""
    
    # Invalid JSX (missing closing tag)
    invalid_jsx = """
import React from 'react';

const TestComponent = () => {
    return (
        <div className="test">
            <h1>Hello World
        </div>
    );
};

export default TestComponent;
"""
    
    print("Testing valid JSX:", is_valid_jsx(valid_jsx))
    print("Testing invalid JSX:", is_valid_jsx(invalid_jsx))
    print("Invalid JSX error:", get_validation_errors(invalid_jsx))


if __name__ == "__main__":
    test_validator()
