
import React from 'react';
import { SparklesIcon } from '../ui/icons';

const Hero: React.FC = () => {
  return (
    <div className="text-center py-8">
      <h1 className="text-4xl md:text-5xl font-bold text-slate-900 dark:text-slate-100 tracking-tight">
        What are you designing today?
      </h1>
      <p className="mt-4 max-w-2xl mx-auto text-lg text-slate-600 dark:text-slate-400">
        Start by describing your vision or select a tool to begin. Let MIMAN DESIGN bring your ideas to life.
      </p>
      <div className="mt-8 max-w-xl mx-auto">
        <div className="relative">
          <input
            type="text"
            placeholder="e.g., 'A modern villa in the Swiss Alps, daytime, hyperrealistic'"
            className="w-full pl-5 pr-12 py-4 bg-white dark:bg-brand-dark-800 border border-slate-300 dark:border-slate-700 rounded-lg focus:ring-2 focus:ring-brand-blue-500 focus:outline-none transition duration-200"
          />
          <button className="absolute inset-y-0 right-0 flex items-center justify-center px-4 text-brand-blue-500 dark:text-brand-blue-400 hover:text-brand-blue-600 dark:hover:text-brand-blue-300">
            <SparklesIcon className="w-6 h-6" />
          </button>
        </div>
      </div>
    </div>
  );
};

export default Hero;