
import React from 'react';
import { MOCK_USER } from '../../constants';
import { BellIcon, Bars3Icon, SunIcon, MoonIcon } from '../ui/icons';
import { AITool, } from '../../types';
import { Theme } from '../../App';

interface HeaderProps {
    activeView: string;
    activeTool: AITool | null;
    onMenuClick: () => void;
    theme: Theme;
    onToggleTheme: () => void;
}

const Header: React.FC<HeaderProps> = ({ activeView, activeTool, onMenuClick, theme, onToggleTheme }) => {
  
    const getTitle = () => {
        if (activeView === 'ai-tool' && activeTool) {
            return activeTool.name;
        }
        if (activeView === 'dashboard') {
            return 'Dashboard';
        }
        return activeView.charAt(0).toUpperCase() + activeView.slice(1);
    }

  return (
    <header className="flex-shrink-0 bg-white/80 dark:bg-brand-dark-900/50 backdrop-blur-sm border-b border-slate-200 dark:border-slate-700/50 px-4 sm:px-6 lg:px-8">
      <div className="flex items-center justify-between h-16">
        <div className="flex items-center">
            <button 
                onClick={onMenuClick} 
                className="md:hidden mr-3 -ml-1 p-1 text-slate-500 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white"
                aria-label="Open sidebar"
            >
                <Bars3Icon className="w-6 h-6" />
            </button>
            <h2 className="text-lg font-semibold text-slate-900 dark:text-slate-200">{getTitle()}</h2>
        </div>
        <div className="flex items-center space-x-2 sm:space-x-4">
            <div className="text-sm text-right">
                <span className="font-semibold text-brand-blue-500 dark:text-brand-blue-400">{MOCK_USER.credits.toLocaleString()}</span>
                <span className="text-slate-500 dark:text-slate-400 hidden sm:inline"> Credits</span>
            </div>
            <button
                onClick={onToggleTheme}
                className="p-2 rounded-full hover:bg-slate-200 dark:hover:bg-slate-700/50 transition-colors"
                aria-label="Toggle theme"
            >
                {theme === 'light' ? (
                    <MoonIcon className="h-6 w-6 text-slate-600" />
                ) : (
                    <SunIcon className="h-6 w-6 text-slate-400" />
                )}
            </button>
            <button className="p-2 rounded-full hover:bg-slate-200 dark:hover:bg-slate-700/50 transition-colors" aria-label="Notifications">
                <BellIcon className="h-6 w-6 text-slate-600 dark:text-slate-400" />
            </button>
             <div className="flex items-center space-x-3">
                <img
                    className="h-9 w-9 rounded-full object-cover"
                    src={MOCK_USER.avatarUrl}
                    alt={MOCK_USER.name}
                />
                <div className="hidden sm:block">
                    <p className="text-sm font-medium text-slate-900 dark:text-slate-200 truncate">{MOCK_USER.name}</p>
                    <p className="text-xs text-slate-500 dark:text-slate-400 truncate">{MOCK_USER.email}</p>
                </div>
            </div>
        </div>
      </div>
    </header>
  );
};

export default Header;