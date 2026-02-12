
import React from 'react';
import { AI_TOOLS } from '../../constants';
import ToolCard from './ToolCard';
import Button from '../ui/Button';

interface ToolsPageProps {
    onLaunchTool: (toolId: string) => void;
    onNavigate: (view: string) => void;
}

const ToolsPage: React.FC<ToolsPageProps> = ({ onLaunchTool, onNavigate }) => {
  return (
    <div className="space-y-8">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold text-slate-900 dark:text-slate-100">Popular Tools</h1>
          <p className="mt-1 text-slate-600 dark:text-slate-400">Discover the most used tools by architects and designers</p>
        </div>
        <Button variant="secondary" onClick={() => {}}>
            Explore all tools
        </Button>
      </div>
      
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-6">
        {AI_TOOLS.map((tool) => (
          <ToolCard 
            key={tool.id} 
            tool={tool}
            onLaunch={() => onLaunchTool(tool.id)}
            onNewProject={() => onLaunchTool('studio')}
          />
        ))}
      </div>
    </div>
  );
};

export default ToolsPage;
