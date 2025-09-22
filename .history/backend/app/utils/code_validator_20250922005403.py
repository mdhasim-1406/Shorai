"""
Code validation utility for ensuring AI-generated JSX components are syntactically correct.
Implements the critical "Code Sanity" protocol to prevent malformed code from reaching frontend.
"""

import esprima
import logging
import re
from typing import Tuple, Optional

logger = logging.getLogger(__name__)


def is_valid_jsx(code: str) -> bool:
    """
    Validates if the given string is syntactically correct JSX.
    
    Args:
        code: The JSX/React component code to validate
        
    Returns:
        True if valid, False otherwise
    """
    try:
        # Clean the code first
        cleaned_code = _clean_jsx_code(code)
        
        # Parse with JSX support
        esprima.parseScript(cleaned_code, {'jsx': True})
        logger.info("JSX validation successful")
        return True
        
    except esprima.Error as e:
        logger.warning(f"JSX Validation Failed: {e}")
        return False
    except Exception as e:
        logger.error(f"Unexpected error during JSX validation: {e}")
        return False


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
        cleaned_code = _clean_jsx_code(code)
        esprima.parseScript(cleaned_code, {'jsx': True})
        return None
        
    except esprima.Error as e:
        return str(e)
    except Exception as e:
        return f"Unexpected validation error: {str(e)}"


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
