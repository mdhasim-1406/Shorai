/**
 * LoadingSpinner Component
 * Animated loading indicator with progress messages
 */

import React, { useState, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Github, Sparkles, Code, Palette } from 'lucide-react';

const LoadingSpinner = ({ username, jobStatus, jobProgress, onCancel }) => {
  const [currentStep, setCurrentStep] = useState(0);
  
  // Update current step based on real job progress or fallback to simulation
  useEffect(() => {
    if (jobProgress && jobProgress.completed_steps !== undefined) {
      // Use real progress from backend
      setCurrentStep(jobProgress.completed_steps);
    } else {
      // Fallback to simulated progress for better UX
      const timer = setTimeout(() => {
        setCurrentStep(prev => (prev + 1) % loadingSteps.length);
      }, 3000);
      
      return () => clearTimeout(timer);
    }
  }, [jobProgress]);
  
  const loadingSteps = [
    {
      icon: Github,
      title: "Analyzing GitHub Profile",
      description: jobProgress?.current_step || `Fetching ${username}'s repositories and contributions`,
      duration: 3000
    },
    {
      icon: Sparkles,
      title: "AI Processing",
      description: jobProgress?.current_step || "Extracting skills, projects, and achievements",
      duration: 4000
    },
    {
      icon: Code,
      title: "Generating Portfolio",
      description: jobProgress?.current_step || "Creating personalized bio and project descriptions",
      duration: 3000
    },
    {
      icon: Palette,
      title: "Building React Component",
      description: "Crafting beautiful UI with Tailwind CSS",
      duration: 2000
    }
  ];

  useEffect(() => {
    if (jobProgress && jobProgress.completed_steps !== undefined) {
      // Use real progress from backend
      setCurrentStep(Math.min(jobProgress.completed_steps, loadingSteps.length - 1));
      return; // Don't run simulation if we have real progress
    }
    
    // Fallback simulation for better UX when no real progress available
    const timer = setTimeout(() => {
      if (currentStep < loadingSteps.length - 1) {
        setCurrentStep(currentStep + 1);
      }
    }, loadingSteps[currentStep]?.duration || 3000);

    return () => clearTimeout(timer);
  }, [currentStep, loadingSteps, jobProgress]);

  // Calculate progress percentage based on real or simulated progress
  const progressPercentage = jobProgress && jobProgress.total_steps 
    ? (jobProgress.completed_steps / jobProgress.total_steps) * 100
    : ((currentStep + 1) / loadingSteps.length) * 100;

  return (
    <motion.div
      initial={{ opacity: 0, scale: 0.9 }}
      animate={{ opacity: 1, scale: 1 }}
      exit={{ opacity: 0, scale: 0.9 }}
      transition={{ duration: 0.5 }}
      className="w-full max-w-2xl mx-auto"
    >
      <div className="card text-center">
        {/* Header */}
        <motion.div
          className="mb-8"
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.2 }}
        >
          <h2 className="text-2xl font-bold gradient-text mb-2">
            Creating Your Portfolio
          </h2>
          <p className="text-gray-400">
            This might take a moment while we work our magic ✨
          </p>
        </motion.div>

        {/* Main Spinner */}
        <motion.div
          className="relative mb-8"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ delay: 0.4 }}
        >
          {/* Outer Ring */}
          <motion.div
            className="w-32 h-32 mx-auto rounded-full border-4 border-gray-800"
            style={{
              background: `conic-gradient(from 0deg, #3b82f6 0%, #3b82f6 ${progressPercentage}%, #374151 ${progressPercentage}%, #374151 100%)`
            }}
          >
            {/* Inner Circle */}
            <div className="w-24 h-24 bg-gray-900 rounded-full m-auto mt-4 flex items-center justify-center">
              <AnimatePresence mode="wait">
                <motion.div
                  key={currentStep}
                  initial={{ opacity: 0, scale: 0.5, rotate: -180 }}
                  animate={{ opacity: 1, scale: 1, rotate: 0 }}
                  exit={{ opacity: 0, scale: 0.5, rotate: 180 }}
                  transition={{ duration: 0.5 }}
                  className="text-primary-400"
                >
                  {React.createElement(loadingSteps[currentStep]?.icon || Sparkles, {
                    className: "w-10 h-10"
                  })}
                </motion.div>
              </AnimatePresence>
            </div>
          </motion.div>

          {/* Progress Percentage */}
          <motion.div
            className="mt-4"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ delay: 0.6 }}
          >
            <span className="text-2xl font-bold text-primary-400">
              {Math.round(progressPercentage)}%
            </span>
          </motion.div>
        </motion.div>

        {/* Current Step Info */}
        <AnimatePresence mode="wait">
          <motion.div
            key={currentStep}
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -20 }}
            transition={{ duration: 0.4 }}
            className="mb-8"
          >
            <h3 className="text-xl font-semibold text-gray-200 mb-2">
              {loadingSteps[currentStep]?.title}
            </h3>
            <p className="text-gray-400">
              {loadingSteps[currentStep]?.description}
            </p>
          </motion.div>
        </AnimatePresence>

        {/* Progress Steps */}
        <div className="space-y-3">
          {loadingSteps.map((step, index) => (
            <motion.div
              key={index}
              className={`flex items-center gap-3 p-3 rounded-lg transition-all duration-300 ${
                index <= currentStep
                  ? 'bg-primary-500/10 border border-primary-500/20'
                  : 'bg-gray-800/30'
              }`}
              initial={{ opacity: 0, x: -20 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ delay: 0.8 + index * 0.1 }}
            >
              <div className={`p-2 rounded-lg ${
                index <= currentStep ? 'bg-primary-500/20' : 'bg-gray-700'
              }`}>
                <step.icon className={`w-4 h-4 ${
                  index <= currentStep ? 'text-primary-400' : 'text-gray-500'
                }`} />
              </div>
              
              <div className="flex-1 text-left">
                <p className={`font-medium ${
                  index <= currentStep ? 'text-gray-200' : 'text-gray-500'
                }`}>
                  {step.title}
                </p>
              </div>
              
              {index < currentStep && (
                <motion.div
                  initial={{ scale: 0 }}
                  animate={{ scale: 1 }}
                  className="w-5 h-5 bg-green-500 rounded-full flex items-center justify-center"
                >
                  <svg className="w-3 h-3 text-white" fill="currentColor" viewBox="0 0 20 20">
                    <path fillRule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clipRule="evenodd" />
                  </svg>
                </motion.div>
              )}
              
              {index === currentStep && (
                <motion.div
                  animate={{ rotate: 360 }}
                  transition={{ duration: 2, repeat: Infinity, ease: "linear" }}
                  className="w-5 h-5 border-2 border-primary-400 border-t-transparent rounded-full"
                />
              )}
            </motion.div>
          ))}
        </div>

        {/* Cancel Button */}
        {onCancel && (
          <motion.div
            className="mt-6"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ delay: 2 }}
          >
            <button
              onClick={onCancel}
              className="px-4 py-2 text-sm text-gray-400 hover:text-gray-200 border border-gray-600 hover:border-gray-500 rounded-lg transition-colors"
            >
              Cancel Generation
            </button>
          </motion.div>
        )}

        {/* Fun Fact */}
        <motion.div
          className="mt-8 p-4 bg-gradient-to-r from-primary-500/10 to-purple-500/10 rounded-xl border border-primary-500/20"
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 1.5 }}
        >
          <p className="text-sm text-gray-300">
            💡 <strong>Did you know?</strong> Our AI analyzes your coding patterns, 
            project complexity, and contribution history to create a truly personalized portfolio!
          </p>
        </motion.div>

        {/* Floating Particles */}
        <div className="absolute inset-0 pointer-events-none overflow-hidden">
          {[...Array(6)].map((_, i) => (
            <motion.div
              key={i}
              className="absolute w-2 h-2 bg-primary-400/30 rounded-full"
              style={{
                left: `${Math.random() * 100}%`,
                top: `${Math.random() * 100}%`,
              }}
              animate={{
                y: [-20, -40, -20],
                opacity: [0.3, 1, 0.3],
                scale: [0.5, 1, 0.5],
              }}
              transition={{
                duration: 3 + Math.random() * 2,
                repeat: Infinity,
                delay: Math.random() * 2,
              }}
            />
          ))}
        </div>
      </div>
    </motion.div>
  );
};

export default LoadingSpinner;
