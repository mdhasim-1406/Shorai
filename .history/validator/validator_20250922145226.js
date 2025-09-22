/**
 * Shorai JSX Validator Microservice
 * 
 * High-reliability JSX validation service using Babel parser.
 * Implements the "Code Sanity" protocol to prevent malformed JSX from reaching frontend.
 */

const express = require('express');
const cors = require('cors');
const { parse } = require('@babel/parser');
const traverse = require('@babel/traverse').default;

const app = express();
const PORT = process.env.PORT || 3001;

// Middleware
app.use(cors());
app.use(express.json({ limit: '10mb' }));
app.use(express.text({ type: 'text/plain', limit: '10mb' }));

// Health check endpoint
app.get('/health', (req, res) => {
    res.json({ 
        status: 'healthy', 
        service: 'shorai-jsx-validator',
        timestamp: new Date().toISOString()
    });
});

// Main validation endpoint
app.post('/validate', async (req, res) => {
    try {
        const { code } = req.body;
        
        if (!code || typeof code !== 'string') {
            return res.status(400).json({
                valid: false,
                error: 'No code provided or invalid format',
                details: 'Request body must contain a "code" field with JSX string'
            });
        }

        // Perform comprehensive JSX validation
        const validationResult = await validateJSXCode(code);
        
        res.json(validationResult);
        
    } catch (error) {
        console.error('Validation service error:', error);
        res.status(500).json({
            valid: false,
            error: 'Internal validation service error',
            details: error.message
        });
    }
});

// Batch validation endpoint for multiple components
app.post('/validate/batch', async (req, res) => {
    try {
        const { components } = req.body;
        
        if (!Array.isArray(components)) {
            return res.status(400).json({
                error: 'Request body must contain a "components" array'
            });
        }

        const results = await Promise.all(
            components.map(async (component, index) => {
                try {
                    const result = await validateJSXCode(component.code || component);
                    return {
                        index,
                        id: component.id || `component_${index}`,
                        ...result
                    };
                } catch (error) {
                    return {
                        index,
                        id: component.id || `component_${index}`,
                        valid: false,
                        error: error.message
                    };
                }
            })
        );

        res.json({ results });
        
    } catch (error) {
        console.error('Batch validation error:', error);
        res.status(500).json({
            error: 'Batch validation service error',
            details: error.message
        });
    }
});

/**
 * Comprehensive JSX validation using Babel parser
 * 
 * @param {string} code - JSX code to validate
 * @returns {Object} Validation result with detailed feedback
 */
async function validateJSXCode(code) {
    const result = {
        valid: false,
        error: null,
        warnings: [],
        details: {},
        suggestions: []
    };

    try {
        // Clean the code first
        const cleanedCode = cleanJSXCode(code);
        
        // Parse with Babel using JSX plugin
        const ast = parse(cleanedCode, {
            sourceType: 'module',
            allowImportExportEverywhere: true,
            allowReturnOutsideFunction: false,
            plugins: [
                'jsx',
                'typescript',
                'decorators-legacy',
                'classProperties',
                'functionBind'
            ]
        });

        // Perform structural analysis
        const analysis = analyzeAST(ast);
        
        // Validate React component structure
        const componentValidation = validateReactComponent(analysis);
        
        result.valid = componentValidation.isValid;
        result.details = {
            hasReactImport: analysis.hasReactImport,
            hasDefaultExport: analysis.hasDefaultExport,
            componentCount: analysis.components.length,
            jsxElementCount: analysis.jsxElements.length,
            syntaxValid: true
        };
        result.warnings = componentValidation.warnings;
        result.suggestions = componentValidation.suggestions;

        if (!result.valid) {
            result.error = componentValidation.error;
        }

    } catch (parseError) {
        result.valid = false;
        result.error = parseError.message;
        result.details.syntaxValid = false;
        
        // Provide helpful error categorization
        if (parseError.message.includes('Unexpected token')) {
            result.suggestions.push('Check for unclosed JSX tags or missing parentheses');
        }
        if (parseError.message.includes('JSX')) {
            result.suggestions.push('Verify JSX syntax - ensure all tags are properly closed');
        }
        if (parseError.message.includes('import')) {
            result.suggestions.push('Check import statements for proper syntax');
        }
    }

    return result;
}

/**
 * Clean JSX code for better parsing success
 */
function cleanJSXCode(code) {
    // Remove markdown code blocks
    let cleaned = code.replace(/```[a-zA-Z]*\n?/g, '').replace(/```/g, '');
    
    // Remove any leading/trailing whitespace
    cleaned = cleaned.trim();
    
    // Ensure proper line endings
    cleaned = cleaned.replace(/\r\n/g, '\n');
    
    return cleaned;
}

/**
 * Analyze AST structure for React component patterns
 */
function analyzeAST(ast) {
    const analysis = {
        hasReactImport: false,
        hasDefaultExport: false,
        components: [],
        jsxElements: [],
        imports: [],
        exports: []
    };

    traverse(ast, {
        ImportDeclaration(path) {
            analysis.imports.push({
                source: path.node.source.value,
                specifiers: path.node.specifiers.map(spec => ({
                    type: spec.type,
                    name: spec.local.name
                }))
            });
            
            if (path.node.source.value === 'react') {
                analysis.hasReactImport = true;
            }
        },

        ExportDefaultDeclaration(path) {
            analysis.hasDefaultExport = true;
            analysis.exports.push({
                type: 'default',
                declaration: path.node.declaration.type
            });
        },

        FunctionDeclaration(path) {
            if (isReactComponent(path.node)) {
                analysis.components.push({
                    name: path.node.id.name,
                    type: 'function'
                });
            }
        },

        VariableDeclarator(path) {
            if (path.node.init && isReactComponent(path.node.init)) {
                analysis.components.push({
                    name: path.node.id.name,
                    type: 'arrow'
                });
            }
        },

        JSXElement(path) {
            analysis.jsxElements.push({
                tagName: path.node.openingElement.name.name || 'Fragment',
                selfClosing: path.node.openingElement.selfClosing
            });
        }
    });

    return analysis;
}

/**
 * Check if a node represents a React component
 */
function isReactComponent(node) {
    // Function components
    if (node.type === 'FunctionDeclaration' || 
        node.type === 'ArrowFunctionExpression') {
        return true; // Simple heuristic - could be enhanced
    }
    return false;
}

/**
 * Validate React component structure and best practices
 */
function validateReactComponent(analysis) {
    const validation = {
        isValid: true,
        error: null,
        warnings: [],
        suggestions: []
    };

    // Check for React import
    if (!analysis.hasReactImport) {
        validation.warnings.push('Missing React import statement');
        validation.suggestions.push('Add: import React from \'react\';');
    }

    // Check for default export
    if (!analysis.hasDefaultExport) {
        validation.isValid = false;
        validation.error = 'Component must have a default export';
        validation.suggestions.push('Add: export default ComponentName;');
        return validation;
    }

    // Check for at least one component
    if (analysis.components.length === 0) {
        validation.isValid = false;
        validation.error = 'No React component found';
        validation.suggestions.push('Define a React component function or arrow function');
        return validation;
    }

    // Check for JSX elements
    if (analysis.jsxElements.length === 0) {
        validation.warnings.push('No JSX elements found in component');
        validation.suggestions.push('Component should return JSX elements');
    }

    // Additional best practice checks
    if (analysis.components.length > 1) {
        validation.warnings.push('Multiple components in single file - consider splitting');
    }

    return validation;
}

// Error handling middleware
app.use((error, req, res, next) => {
    console.error('Unhandled error:', error);
    res.status(500).json({
        valid: false,
        error: 'Internal server error',
        details: error.message
    });
});

// Start server
app.listen(PORT, () => {
    console.log(`🚀 Shorai JSX Validator running on port ${PORT}`);
    console.log(`📊 Health check: http://localhost:${PORT}/health`);
    console.log(`🔍 Validation endpoint: http://localhost:${PORT}/validate`);
});

module.exports = app;
