
import React, { useState, useEffect } from 'react';
import Sidebar from './components/layout/Sidebar';
import Header from './components/layout/Header';
import Dashboard from './components/dashboard/Dashboard';
import ToolsPage from './components/tools/ToolsPage';
import AIToolInterface from './components/ai-tools/AIToolInterface';
import ProjectsPage from './components/projects/ProjectsPage';
import RendersPage from './components/renders/RendersPage';
import AssetsPage from './components/assets/AssetsPage';
import WorkflowModal from './components/workflows/WorkflowModal';
import { AI_TOOLS, MOCK_PROJECTS, MOCK_ASSETS, MOCK_WORKFLOWS, MOCK_RENDERS } from './constants';
import { AITool, Project, Render, Asset } from './types';

export type Theme = 'light' | 'dark';

const App: React.FC = () => {
  const [activeView, setActiveView] = useState('dashboard');
  const [activeTool, setActiveTool] = useState<AITool | null>(null);
  const [isSidebarOpen, setIsSidebarOpen] = useState(false);
  const [projects, setProjects] = useState<Project[]>(MOCK_PROJECTS);
  const [renders, setRenders] = useState<Render[]>(MOCK_RENDERS);
  const [assets, setAssets] = useState<Asset[]>(MOCK_ASSETS);
  const [theme, setTheme] = useState<Theme>('dark');
  const [isWorkflowModalOpen, setIsWorkflowModalOpen] = useState(false);

  useEffect(() => {
    if (theme === 'dark') {
      document.documentElement.classList.add('dark');
    } else {
      document.documentElement.classList.remove('dark');
    }
  }, [theme]);

  const handleToggleTheme = () => {
    setTheme(theme === 'light' ? 'dark' : 'light');
  };

  const handleNavigate = (view: string) => {
    setActiveTool(null);
    setActiveView(view);
    // Close sidebar on navigation on mobile devices
    if (window.innerWidth < 768) {
        setIsSidebarOpen(false);
    }
  };

  const handleOpenWorkflowModal = () => {
    setIsWorkflowModalOpen(true);
  };
  
  const handleLaunchTool = (toolId: string) => {
    const tool = AI_TOOLS.find(t => t.id === toolId);
    if (tool) {
        if (tool.isStudio) {
            handleOpenWorkflowModal();
        } else {
            setActiveTool(tool);
            setActiveView('ai-tool');
        }
        // Close sidebar on tool launch on mobile devices
        if (window.innerWidth < 768) {
            setIsSidebarOpen(false);
        }
    }
  };

  const handleAddProject = (projectName: string) => {
    const newProject: Project = {
      id: `proj-${Date.now()}`,
      name: projectName,
      lastUpdated: 'just now',
      thumbnailUrl: `https://picsum.photos/seed/${projectName.replace(/\s/g, '')}${Date.now()}/400/300`,
    };
    setProjects(prevProjects => [newProject, ...prevProjects]);
    setIsWorkflowModalOpen(false);
    handleNavigate('projects');
  };

  const handleAddRender = (renderData: Omit<Render, 'id' | 'createdAt'>) => {
    const newRender: Render = {
      id: `render-${Date.now()}`,
      ...renderData,
      createdAt: new Date(),
    };
    setRenders(prevRenders => [newRender, ...prevRenders]);
  };

  const handleAddAsset = (assetName: string) => {
    const newAsset: Asset = {
      id: `asset-${Date.now()}`,
      name: assetName,
      thumbnailUrl: `https://i.imgur.com/5V36S4s.png`, // Placeholder thumbnail
      polyCount: 0,
      status: 'Processing',
      progress: 0,
    };
    setAssets(prevAssets => [newAsset, ...prevAssets]);

    // Simulate processing progress
    const interval = setInterval(() => {
      setAssets(prev => prev.map(asset => {
        if (asset.id === newAsset.id && asset.progress! < 100) {
          const newProgress = Math.min(asset.progress! + Math.round(Math.random() * 10) + 5, 100);
          return { ...asset, progress: newProgress };
        }
        return asset;
      }));
    }, 500);

    setTimeout(() => {
      clearInterval(interval);
      setAssets(prev => prev.map(asset => {
        if (asset.id === newAsset.id) {
          return { ...asset, status: 'Completed', progress: 100, polyCount: Math.floor(Math.random() * 200000) + 50000 };
        }
        return asset;
      }));
    }, 8000); // Complete after 8 seconds
  };

  const renderContent = () => {
    switch (activeView) {
      case 'dashboard':
        return <Dashboard onLaunchTool={handleLaunchTool} projects={projects} />;
      case 'tools':
        return <ToolsPage onLaunchTool={handleLaunchTool} onNavigate={handleNavigate} />;
      case 'ai-tool':
        return activeTool ? <AIToolInterface tool={activeTool} onAddRender={handleAddRender} /> : <Dashboard onLaunchTool={handleLaunchTool} projects={projects} />;
      case 'projects':
        return <ProjectsPage projects={projects} onAddProject={handleAddProject} />;
      case 'renders':
        return <RendersPage renders={renders} />;
      case 'assets':
        return <AssetsPage assets={assets} onAddAsset={handleAddAsset} />;
      case 'workflows':
      case 'feed':
      case 'profile':
        return <div className="p-8 text-center"><h1 className="text-2xl font-bold">{activeView.charAt(0).toUpperCase() + activeView.slice(1)}</h1><p>This section is under construction.</p></div>;
      default:
        return <Dashboard onLaunchTool={handleLaunchTool} projects={projects} />;
    }
  };
  
  return (
    <div className="flex h-screen bg-slate-50 text-slate-800 dark:bg-brand-dark-900 dark:text-slate-300">
      <Sidebar 
        activeView={activeView} 
        onNavigate={handleNavigate}
        isOpen={isSidebarOpen}
        setIsOpen={setIsSidebarOpen}
        onNewProjectClick={handleOpenWorkflowModal}
      />
      <div className="flex-1 flex flex-col overflow-hidden">
        <Header 
            activeView={activeView} 
            activeTool={activeTool}
            onMenuClick={() => setIsSidebarOpen(true)}
            theme={theme}
            onToggleTheme={handleToggleTheme}
        />
        <main className="flex-1 overflow-y-auto p-4 sm:p-6 lg:p-8">
            {renderContent()}
        </main>
      </div>
      <WorkflowModal 
        isOpen={isWorkflowModalOpen} 
        onClose={() => setIsWorkflowModalOpen(false)}
        workflows={MOCK_WORKFLOWS}
        onSelectWorkflow={(workflowId) => {
            console.log(`Selected workflow: ${workflowId}`);
            // For now, just launch the first non-studio tool as a demo
            const toolToLaunch = AI_TOOLS.find(t => !t.isStudio);
            if(toolToLaunch) {
                setIsWorkflowModalOpen(false);
                handleLaunchTool(toolToLaunch.id);
            }
        }}
      />
    </div>
  );
};

export default App;
