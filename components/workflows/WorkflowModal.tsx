
import React, { useEffect } from 'react';
import ReactDOM from 'react-dom';
import { Workflow } from '../../types';
import { XMarkIcon } from '../ui/icons';
import WorkflowCard from './WorkflowCard';

interface WorkflowModalProps {
  isOpen: boolean;
  onClose: () => void;
  workflows: Workflow[];
  onSelectWorkflow: (workflowId: string) => void;
}

const WorkflowModal: React.FC<WorkflowModalProps> = ({ isOpen, onClose, workflows, onSelectWorkflow }) => {

  useEffect(() => {
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        onClose();
      }
    };
    if (isOpen) {
      document.body.style.overflow = 'hidden';
      document.addEventListener('keydown', handleKeyDown);
    }
    return () => {
      document.body.style.overflow = 'auto';
      document.removeEventListener('keydown', handleKeyDown);
    };
  }, [isOpen, onClose]);

  if (!isOpen) {
    return null;
  }

  return ReactDOM.createPortal(
    <>
      <style>{`
        .workflow-modal-content::-webkit-scrollbar {
          width: 8px;
        }
        .workflow-modal-content::-webkit-scrollbar-track {
          background: #1e293b; /* slate-800 */
        }
        .workflow-modal-content::-webkit-scrollbar-thumb {
          background: #475569; /* slate-600 */
          border-radius: 4px;
        }
        .workflow-modal-content::-webkit-scrollbar-thumb:hover {
          background: #64748b; /* slate-500 */
        }
      `}</style>
      <div
        className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-sm"
        aria-labelledby="workflow-modal-title"
        role="dialog"
        aria-modal="true"
        onClick={onClose}
      >
        <div
          className="relative flex flex-col w-full max-w-6xl h-[90vh] max-h-[800px] bg-brand-dark-800 border border-slate-700/50 rounded-lg shadow-xl m-4"
          onClick={(e) => e.stopPropagation()}
        >
            <header className="flex-shrink-0 flex items-center justify-between p-6 border-b border-slate-700/50">
                <h2 id="workflow-modal-title" className="text-2xl font-semibold text-slate-100">
                    Let's create something amazing
                </h2>
                <button
                    onClick={onClose}
                    className="p-1.5 text-slate-400 rounded-full hover:bg-slate-700/50 hover:text-white transition-colors"
                    aria-label="Close modal"
                >
                    <XMarkIcon className="w-6 h-6" />
                </button>
            </header>
            <div className="flex-1 overflow-y-auto p-8 workflow-modal-content">
                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-8">
                    {workflows.map(workflow => (
                        <WorkflowCard 
                            key={workflow.id} 
                            workflow={workflow} 
                            onSelect={() => onSelectWorkflow(workflow.id)}
                        />
                    ))}
                </div>
            </div>
        </div>
      </div>
    </>,
    document.body
  );
};

export default WorkflowModal;
