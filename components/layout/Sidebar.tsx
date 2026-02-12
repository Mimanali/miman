
import React from 'react';
import { PlusIcon, ChartBarIcon, FolderIcon, PhotoIcon, CubeIcon, ShareIcon, UserCircleIcon, XMarkIcon, Squares2X2Icon, EllipsisVerticalIcon } from '../ui/icons';
import { Logo } from '../ui/Logo';
import { MOCK_USER } from '../../constants';

interface SidebarProps {
  activeView: string;
  onNavigate: (view: string) => void;
  isOpen: boolean;
  setIsOpen: (isOpen: boolean) => void;
  onNewProjectClick: () => void;
}

const Sidebar: React.FC<SidebarProps> = ({ activeView, onNavigate, isOpen, setIsOpen, onNewProjectClick }) => {

    const navItems = [
        { id: 'dashboard', label: 'Dashboard', icon: ChartBarIcon },
        { id: 'tools', label: 'Tools', icon: Squares2X2Icon },
        { id: 'projects', label: 'Projects', icon: FolderIcon },
        { id: 'renders', label: 'Renders', icon: PhotoIcon },
        { id: 'assets', label: 'Assets', icon: CubeIcon },
        { id: 'workflows', label: 'Workflows', icon: ShareIcon },
        { id: 'feed', label: 'Feed', icon: ChartBarIcon },
        { id: 'profile', label: 'Profile', icon: UserCircleIcon },
    ];

  return (
    <>
        {/* Overlay for mobile */}
        <div
            className={`fixed inset-0 bg-black/60 z-20 md:hidden transition-opacity ${isOpen ? 'opacity-100' : 'opacity-0 pointer-events-none'}`}
            onClick={() => setIsOpen(false)}
            aria-hidden="true"
        ></div>
        <aside 
            className={`fixed inset-y-0 left-0 z-30 w-64 bg-white dark:bg-brand-dark-800 flex flex-col p-4 border-r border-slate-200 dark:border-slate-700/50 transform transition-transform duration-300 ease-in-out md:relative md:translate-x-0 ${isOpen ? 'translate-x-0' : '-translate-x-full'}`}
            aria-label="Sidebar"
        >
            <div className="flex items-center justify-between mb-8">
                <div className="flex items-center">
                    <Logo className="w-8 h-8 text-brand-blue-500 mr-3" />
                    <h1 className="text-xl font-bold text-slate-900 dark:text-white tracking-tight">MIMAN DESIGN</h1>
                </div>
                <button 
                    onClick={() => setIsOpen(false)} 
                    className="md:hidden p-1 text-slate-500 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white"
                    aria-label="Close sidebar"
                >
                    <XMarkIcon className="w-6 h-6" />
                </button>
            </div>

            <button onClick={onNewProjectClick} className="flex items-center justify-center w-full bg-brand-blue-600 hover:bg-brand-blue-700 text-white font-semibold py-2.5 px-4 rounded-lg transition-colors duration-200 mb-8">
                <PlusIcon className="w-5 h-5 mr-2" />
                New Project
            </button>

            <nav className="flex-1 space-y-2">
                {navItems.map((item) => (
                    <a
                        key={item.id}
                        href="#"
                        onClick={(e) => { e.preventDefault(); onNavigate(item.id); }}
                        className={`flex items-center px-3 py-2.5 rounded-lg text-sm font-medium transition-colors duration-200 ${
                        activeView === item.id
                            ? 'bg-brand-blue-50 text-brand-blue-600 dark:bg-brand-blue-600/20 dark:text-brand-blue-300'
                            : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900 dark:text-slate-400 dark:hover:bg-slate-700/50 dark:hover:text-slate-200'
                        }`}
                    >
                        <item.icon className="w-5 h-5 mr-3" />
                        {item.label}
                    </a>
                ))}
            </nav>

            <div className="pt-4 border-t border-slate-200 dark:border-slate-700/50">
              <div className="flex items-center justify-between">
                <div className="flex items-center min-w-0">
                  <img
                    className="h-10 w-10 rounded-full object-cover"
                    src={MOCK_USER.avatarUrl}
                    alt={MOCK_USER.name}
                  />
                  <div className="ml-3 min-w-0">
                    <p className="text-sm font-semibold text-slate-900 dark:text-slate-200 truncate">{MOCK_USER.name}</p>
                    <p className="text-xs text-slate-500 dark:text-slate-400 truncate">{MOCK_USER.email}</p>
                  </div>
                </div>
                <button className="flex-shrink-0 p-2 rounded-full text-slate-500 dark:text-slate-400 hover:bg-slate-200 dark:hover:bg-slate-700/50 transition-colors" aria-label="User options">
                  <EllipsisVerticalIcon className="w-5 h-5" />
                </button>
              </div>
            </div>
        </aside>
    </>
  );
};

export default Sidebar;
