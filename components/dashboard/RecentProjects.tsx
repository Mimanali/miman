
import React from 'react';
import { Project } from '../../types';
import Card from '../ui/Card';

interface RecentProjectsProps {
  projects: Project[];
}

const RecentProjects: React.FC<RecentProjectsProps> = ({ projects }) => {
  const recentProjects = projects.slice(0, 4);

  return (
    <div>
      <h2 className="text-2xl font-bold text-slate-900 dark:text-slate-200 mb-4">Recent Projects</h2>
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-6">
        {recentProjects.map((project) => (
          <Card key={project.id} className="overflow-hidden cursor-pointer group">
            <img 
              src={project.thumbnailUrl} 
              alt={project.name}
              className="w-full h-40 object-cover group-hover:scale-105 transition-transform duration-300"
            />
            <div className="p-4">
              <h3 className="font-semibold text-slate-800 dark:text-slate-200 truncate">{project.name}</h3>
              <p className="text-sm text-slate-600 dark:text-slate-400">Updated {project.lastUpdated}</p>
            </div>
          </Card>
        ))}
      </div>
    </div>
  );
};

export default RecentProjects;