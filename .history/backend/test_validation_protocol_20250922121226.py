#!/usr/bin/env python3
"""
Comprehensive test for the "Code Sanity" validation protocol.
Tests the complete pipeline from AI generation to JSX validation and fallbacks.
"""

import asyncio
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.utils.code_validator import (
    is_valid_jsx, 
    get_validation_errors, 
    validate_component_structure,
    extract_component_from_response
)
from app.services.simple_ai_service import simple_ai_service


async def test_validation_protocol():
    """Test the complete validation protocol."""
    print("🔍 Testing Code Sanity Protocol...")
    print("=" * 50)
    
    # Test 1: Valid JSX
    print("\n1. Testing Valid JSX:")
    valid_jsx = """
import React from 'react';

const TestComponent = () => {
    return (
        <div className="container">
            <h1>Hello World</h1>
            <p>This is a valid component</p>
        </div>
    );
};

export default TestComponent;
"""
    result = is_valid_jsx(valid_jsx)
    print(f"   Valid JSX Test: {'✅ PASS' if result else '❌ FAIL'}")
    
    # Test 2: Invalid JSX (unclosed tag)
    print("\n2. Testing Invalid JSX (unclosed tag):")
    invalid_jsx = """
import React from 'react';

const TestComponent = () => {
    return (
        <div className="container">
            <h1>Hello World
            <p>Missing closing h1 tag</p>
        </div>
    );
};

export default TestComponent;
"""
    result = is_valid_jsx(invalid_jsx)
    print(f"   Invalid JSX Test: {'✅ PASS' if not result else '❌ FAIL'}")
    if not result:
        error = get_validation_errors(invalid_jsx)
        print(f"   Error Details: {error}")
    
    # Test 3: Invalid JSX (unbalanced braces)
    print("\n3. Testing Invalid JSX (unbalanced braces):")
    unbalanced_jsx = """
import React from 'react';

const TestComponent = () => {
    return (
        <div className="container">
            <h1>Hello World</h1>
            {someVariable
        </div>
    );
};

export default TestComponent;
"""
    result = is_valid_jsx(unbalanced_jsx)
    print(f"   Unbalanced JSX Test: {'✅ PASS' if not result else '❌ FAIL'}")
    
    # Test 4: Component structure validation
    print("\n4. Testing Component Structure Validation:")
    incomplete_component = """
const TestComponent = () => {
    return <div>Hello</div>;
};
"""
    is_valid, error_msg = validate_component_structure(incomplete_component)
    print(f"   Incomplete Component: {'✅ PASS' if not is_valid else '❌ FAIL'}")
    print(f"   Error: {error_msg}")
    
    # Test 5: Code extraction from AI response
    print("\n5. Testing Code Extraction:")
    ai_response = """
Here's a React component for you:

```jsx
import React from 'react';

const Portfolio = () => {
    return (
        <div>
            <h1>My Portfolio</h1>
        </div>
    );
};

export default Portfolio;
```

This component should work well for your needs.
"""
    extracted = extract_component_from_response(ai_response)
    print(f"   Code Extraction: {'✅ PASS' if 'import React' in extracted else '❌ FAIL'}")
    
    # Test 6: Static fallback generation
    print("\n6. Testing Static Fallback Generation:")
    try:
        sample_github_data = {
            "profile": {
                "name": "Test User",
                "bio": "Software Developer",
                "location": "Test City",
                "avatar_url": "https://example.com/avatar.jpg"
            },
            "repositories": [
                {
                    "name": "test-repo",
                    "description": "A test repository",
                    "language": "JavaScript",
                    "stargazers_count": 10,
                    "html_url": "https://github.com/test/test-repo"
                }
            ]
        }
        
        fallback_code = simple_ai_service._generate_static_fallback(
            github_data=sample_github_data,
            linkedin_data=None,
            style="professional"
        )
        
        is_fallback_valid = is_valid_jsx(fallback_code)
        print(f"   Static Fallback Valid: {'✅ PASS' if is_fallback_valid else '❌ FAIL'}")
        
        if not is_fallback_valid:
            error = get_validation_errors(fallback_code)
            print(f"   Fallback Error: {error}")
            
    except Exception as e:
        print(f"   Static Fallback Test: ❌ FAIL - {str(e)}")
    
    # Test 7: Integration test with validation-aware generation
    print("\n7. Testing Validation-Aware Generation:")
    try:
        # This should use the validation retry logic
        result_code = await simple_ai_service.generate_portfolio_with_fallback(
            github_data=sample_github_data,
            linkedin_data=None,
            style="minimal"
        )
        
        is_result_valid = is_valid_jsx(result_code)
        print(f"   Generated Code Valid: {'✅ PASS' if is_result_valid else '❌ FAIL'}")
        
        if not is_result_valid:
            error = get_validation_errors(result_code)
            print(f"   Generation Error: {error}")
            print(f"   Code Sample: {result_code[:200]}...")
        
    except Exception as e:
        print(f"   Validation-Aware Generation: ❌ FAIL - {str(e)}")
    
    print("\n" + "=" * 50)
    print("🏁 Code Sanity Protocol Test Complete!")


def test_edge_cases():
    """Test edge cases for JSX validation."""
    print("\n🔍 Testing Edge Cases...")
    print("=" * 30)
    
    # Edge case 1: Empty code
    print("1. Empty Code:", is_valid_jsx(""))
    
    # Edge case 2: Only imports
    print("2. Only Imports:", is_valid_jsx("import React from 'react';"))
    
    # Edge case 3: Malformed import
    malformed_import = """
import React from 'react'
const Test = () => <div>Hello</div>;
export default Test;
"""
    print("3. Missing Import Semicolon:", is_valid_jsx(malformed_import))
    
    # Edge case 4: JSX with expressions
    jsx_with_expressions = """
import React from 'react';

const Test = () => {
    const items = [1, 2, 3];
    return (
        <div>
            {items.map(item => <span key={item}>{item}</span>)}
        </div>
    );
};

export default Test;
"""
    print("4. JSX with Expressions:", is_valid_jsx(jsx_with_expressions))
    
    # Edge case 5: Self-closing tags
    self_closing = """
import React from 'react';

const Test = () => {
    return (
        <div>
            <img src="test.jpg" alt="Test" />
            <br />
            <input type="text" value="test" />
        </div>
    );
};

export default Test;
"""
    print("5. Self-Closing Tags:", is_valid_jsx(self_closing))


if __name__ == "__main__":
    print("🚀 Starting Code Sanity Protocol Tests...")
    
    # Run basic validation tests
    test_edge_cases()
    
    # Run comprehensive async tests
    asyncio.run(test_validation_protocol())
    
    print("\n✨ All tests completed!")
