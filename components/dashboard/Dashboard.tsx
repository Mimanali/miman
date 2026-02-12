
import React from 'react';
import Hero from './Hero';
import RecentProjects from './RecentProjects';
import { Project } from '../../types';

interface DashboardProps {
    onLaunchTool: (toolId: string) => void;
    projects: Project[];
}

const Dashboard: React.FC<DashboardProps> = ({ onLaunchTool, projects }) => {
  return (
    <div className="space-y-8">
      <Hero />
      {/* AITools component is removed from here to avoid duplication with the new Tools page */}
      <RecentProjects projects={projects} />
    </div>
  );
};

export default Dashboard;
