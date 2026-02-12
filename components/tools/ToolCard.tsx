
import React from 'react';
import { AITool } from '../../types';
import { PlusIcon, SparklesIcon } from '../ui/icons';

interface ToolCardProps {
    tool: AITool;
    onLaunch: () => void;
    onNewProject: () => void;
}

const ToolCard: React.FC<ToolCardProps> = ({ tool, onLaunch, onNewProject }) => {
    return (
        <div className="group relative flex flex-col justify-between h-[450px] bg-brand-dark-800 rounded-lg overflow-hidden shadow-lg transition-all duration-300 hover:shadow-2xl hover:scale-[1.02]">
            <img src={tool.thumbnailUrl} alt={tool.name} className="absolute inset-0 w-full h-full object-cover transition-transform duration-300 group-hover:scale-110" />
            <div className="absolute inset-0 bg-gradient-to-t from-black/80 via-black/50 to-transparent"></div>
            
            {tool.isStudio && <span className="absolute top-4 left-4 bg-white/90 text-slate-900 text-xs font-semibold px-3 py-1 rounded-full">New!</span>}

            <div className="relative p-6 flex-grow flex flex-col justify-end text-white">
                <h3 className="text-2xl font-bold">{tool.name}</h3>
                <p className="mt-2 text-sm text-slate-300 leading-relaxed line-clamp-3">{tool.description}</p>
            </div>
            
            <div className="relative p-6 bg-brand-dark-900/50 backdrop-blur-sm border-t border-white/10">
                {tool.isStudio ? (
                     <button onClick={onNewProject} className="w-full flex items-center justify-center px-4 py-3 bg-brand-blue-600 hover:bg-brand-blue-700 text-white font-semibold rounded-md transition-colors duration-200">
                        <PlusIcon className="w-5 h-5 mr-2" />
                        New Project
                    </button>
                ) : (
                    <>
                        <button onClick={onLaunch} className="w-full flex items-center justify-center px-4 py-3 bg-brand-blue-600 hover:bg-brand-blue-700 text-white font-semibold rounded-md transition-colors duration-200">
                            Launch Tool
                            <span className="ml-2">→</span>
                        </button>
                        <div className="flex items-center justify-center mt-3 text-xs text-slate-400">
                            <SparklesIcon className="w-4 h-4 mr-1.5 text-brand-blue-400" />
                            <span>
                                {typeof tool.cost === 'number' && tool.cost > 0 ? `${tool.cost} credits` : tool.cost}
                            </span>
                        </div>
                    </>
                )}
            </div>
        </div>
    );
};

export default ToolCard;
