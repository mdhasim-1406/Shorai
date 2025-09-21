/**
 * InputForm Component
 * GitHub username input with animated submit button using Framer Motion
 */

import React, { useState } from 'react';
import { motion } from 'framer-motion';
import { Github, Sparkles, ArrowRight } from 'lucide-react';

const InputForm = ({ onSubmit, isLoading }) => {
  const [username, setUsername] = useState('');
  const [isValid, setIsValid] = useState(true);

  const handleSubmit = (e) => {
    e.preventDefault();
    
    const trimmedUsername = username.trim();
    
    // Basic validation
    if (!trimmedUsername) {
      setIsValid(false);
      return;
    }
    
    // GitHub username validation (basic)
    const githubUsernameRegex = /^[a-z\d](?:[a-z\d]|-(?=[a-z\d])){0,38}$/i;
    if (!githubUsernameRegex.test(trimmedUsername)) {
      setIsValid(false);
      return;
    }
    
    setIsValid(true);
    onSubmit(trimmedUsername);
  };

  const handleInputChange = (e) => {
    setUsername(e.target.value);
    if (!isValid) setIsValid(true); // Reset validation state
  };

  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.6, ease: "easeOut" }}
      className="w-full max-w-2xl mx-auto"
    >
      {/* Header */}
      <motion.div 
        className="text-center mb-8"
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        transition={{ delay: 0.2, duration: 0.6 }}
      >
        <motion.div
          className="inline-flex items-center justify-center w-16 h-16 mb-6 rounded-2xl bg-gradient-to-br from-primary-500 to-purple-600 shadow-2xl"
          whileHover={{ scale: 1.05, rotate: 5 }}
          whileTap={{ scale: 0.95 }}
        >
          <Sparkles className="w-8 h-8 text-white" />
        </motion.div>
        
        <h1 className="text-4xl md:text-5xl font-bold gradient-text mb-4">
          Shorai
        </h1>
        
        <p className="text-xl text-gray-400 max-w-lg mx-auto">
          Transform your GitHub profile into a stunning student portfolio with the power of AI
        </p>
      </motion.div>

      {/* Form */}
      <motion.form
        onSubmit={handleSubmit}
        className="card space-y-6"
        initial={{ opacity: 0, scale: 0.95 }}
        animate={{ opacity: 1, scale: 1 }}
        transition={{ delay: 0.4, duration: 0.6 }}
      >
        <div className="space-y-2">
          <label htmlFor="username" className="block text-sm font-medium text-gray-300">
            GitHub Username
          </label>
          
          <div className="relative">
            <div className="absolute inset-y-0 left-0 pl-4 flex items-center pointer-events-none">
              <Github className={`w-5 h-5 transition-colors duration-200 ${
                isValid ? 'text-gray-400' : 'text-red-400'
              }`} />
            </div>
            
            <motion.input
              type="text"
              id="username"
              value={username}
              onChange={handleInputChange}
              placeholder="e.g., octocat"
              className={`input-field pl-12 ${
                !isValid ? 'border-red-500 focus:border-red-500 focus:ring-red-500/20' : ''
              }`}
              disabled={isLoading}
              whileFocus={{ scale: 1.02 }}
              transition={{ type: "spring", stiffness: 300, damping: 30 }}
            />
            
            {username && (
              <motion.div
                className="absolute inset-y-0 right-0 pr-4 flex items-center"
                initial={{ opacity: 0, scale: 0.8 }}
                animate={{ opacity: 1, scale: 1 }}
                exit={{ opacity: 0, scale: 0.8 }}
              >
                <span className="text-xs text-gray-500">github.com/{username}</span>
              </motion.div>
            )}
          </div>
          
          {!isValid && (
            <motion.p
              initial={{ opacity: 0, y: -10 }}
              animate={{ opacity: 1, y: 0 }}
              className="text-sm text-red-400 flex items-center gap-2"
            >
              <span className="w-4 h-4 rounded-full bg-red-500/20 flex items-center justify-center">
                <span className="w-2 h-2 rounded-full bg-red-400"></span>
              </span>
              Please enter a valid GitHub username
            </motion.p>
          )}
        </div>

        {/* Submit Button */}
        <motion.button
          type="submit"
          disabled={isLoading || !username.trim()}
          className={`w-full btn-primary flex items-center justify-center gap-3 text-lg py-4 ${
            isLoading || !username.trim() ? 'opacity-50 cursor-not-allowed' : ''
          }`}
          whileHover={!isLoading && username.trim() ? { scale: 1.02 } : {}}
          whileTap={!isLoading && username.trim() ? { scale: 0.98 } : {}}
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ delay: 0.6, duration: 0.4 }}
        >
          {isLoading ? (
            <>
              <motion.div
                className="w-6 h-6 border-2 border-white/30 border-t-white rounded-full"
                animate={{ rotate: 360 }}
                transition={{ duration: 1, repeat: Infinity, ease: "linear" }}
              />
              <span className="loading-dots">Generating Portfolio</span>
            </>
          ) : (
            <>
              <Sparkles className="w-6 h-6" />
              <span>Generate Portfolio</span>
              <ArrowRight className="w-5 h-5" />
            </>
          )}
        </motion.button>

        {/* Example usernames */}
        {!isLoading && (
          <motion.div
            className="text-center"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ delay: 0.8, duration: 0.4 }}
          >
            <p className="text-sm text-gray-500 mb-3">Try with these examples:</p>
            <div className="flex flex-wrap justify-center gap-2">
              {['octocat', 'torvalds', 'gaearon'].map((example) => (
                <motion.button
                  key={example}
                  type="button"
                  onClick={() => setUsername(example)}
                  className="px-3 py-1 text-xs bg-gray-800 hover:bg-gray-700 text-gray-300 hover:text-white rounded-lg transition-colors duration-200"
                  whileHover={{ scale: 1.05 }}
                  whileTap={{ scale: 0.95 }}
                  disabled={isLoading}
                >
                  {example}
                </motion.button>
              ))}
            </div>
          </motion.div>
        )}
      </motion.form>

      {/* Features */}
      <motion.div
        className="mt-12 grid grid-cols-1 md:grid-cols-3 gap-6"
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 1, duration: 0.6 }}
      >
        {[
          {
            icon: Github,
            title: "GitHub Analysis",
            description: "Analyzes your repositories, languages, and contribution patterns"
          },
          {
            icon: Sparkles,
            title: "AI Generation",
            description: "Uses advanced AI to create personalized portfolio content"
          },
          {
            icon: ArrowRight,
            title: "Instant Preview",
            description: "Get a live, responsive portfolio preview in seconds"
          }
        ].map((feature, index) => (
          <motion.div
            key={feature.title}
            className="glass-effect rounded-xl p-6 text-center"
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 1.2 + index * 0.1, duration: 0.4 }}
            whileHover={{ y: -5, transition: { duration: 0.2 } }}
          >
            <feature.icon className="w-8 h-8 text-primary-400 mx-auto mb-3" />
            <h3 className="font-semibold text-gray-200 mb-2">{feature.title}</h3>
            <p className="text-sm text-gray-400">{feature.description}</p>
          </motion.div>
        ))}
      </motion.div>
    </motion.div>
  );
};

export default InputForm;
