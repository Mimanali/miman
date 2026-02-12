
import React, { useState } from 'react';
import { Project } from '../../types';
import Card from '../ui/Card';
import Button from '../ui/Button';
import Modal from '../ui/Modal';
import { PlusIcon, EllipsisVerticalIcon } from '../ui/icons';

interface ProjectsPageProps {
  projects: Project[];
  onAddProject: (name: string) => void;
}

const ProjectsPage: React.FC<ProjectsPageProps> = ({ projects, onAddProject }) => {
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [newProjectName, setNewProjectName] = useState('');

  const handleCreateProject = () => {
    if (newProjectName.trim()) {
      onAddProject(newProjectName.trim());
      setNewProjectName('');
      setIsModalOpen(false);
    }
  };

  return (
    <div className="space-y-8">
      <div className="flex items-center justify-between">
        <h1 className="text-3xl font-bold text-slate-900 dark:text-slate-100">Projects</h1>
        <Button onClick={() => setIsModalOpen(true)}>
          <PlusIcon className="w-5 h-5 mr-2" />
          New Project
        </Button>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-6">
        {projects.map((project) => (
          <Card key={project.id} className="overflow-hidden group flex flex-col">
            <div className="relative">
              <img 
                src={project.thumbnailUrl} 
                alt={project.name}
                className="w-full h-40 object-cover group-hover:scale-105 transition-transform duration-300"
              />
               <button className="absolute top-2 right-2 p-1.5 bg-black/20 dark:bg-brand-dark-900/50 rounded-full text-white dark:text-slate-300 hover:bg-black/40 dark:hover:bg-brand-dark-900/80 dark:hover:text-white opacity-0 group-hover:opacity-100 transition-opacity" aria-label={`Options for ${project.name}`}>
                 <EllipsisVerticalIcon className="w-5 h-5" />
               </button>
            </div>
            <div className="p-4 flex-1 flex flex-col justify-between">
              <div>
                <h3 className="font-semibold text-slate-800 dark:text-slate-200 truncate">{project.name}</h3>
                <p className="text-sm text-slate-600 dark:text-slate-400">Updated {project.lastUpdated}</p>
              </div>
            </div>
          </Card>
        ))}
      </div>

      <Modal title="Create New Project" isOpen={isModalOpen} onClose={() => setIsModalOpen(false)}>
        <div className="space-y-4">
          <div>
            <label htmlFor="projectName" className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-2">
              Project Name
            </label>
            <input
              type="text"
              id="projectName"
              value={newProjectName}
              onChange={(e) => setNewProjectName(e.target.value)}
              placeholder="e.g., Downtown Skyscraper Concept"
              className="w-full bg-slate-50 dark:bg-brand-dark-900 border border-slate-300 dark:border-slate-700 rounded-lg p-2 focus:ring-2 focus:ring-brand-blue-500 focus:outline-none transition"
            />
          </div>
          <div className="flex justify-end gap-3">
            <Button variant="secondary" onClick={() => setIsModalOpen(false)}>Cancel</Button>
            <Button onClick={handleCreateProject}>Create Project</Button>
          </div>
        </div>
      </Modal>
    </div>
  );
};

export default ProjectsPage;