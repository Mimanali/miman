
import React from 'react';
import { Workflow } from '../../types';
import Button from '../ui/Button';
import { CheckBadgeIcon } from '../ui/icons';

interface WorkflowCardProps {
    workflow: Workflow;
    onSelect: () => void;
}

const WorkflowCard: React.FC<WorkflowCardProps> = ({ workflow, onSelect }) => {
    return (
        <div className="group relative flex flex-col bg-brand-dark-900 rounded-lg overflow-hidden shadow-lg transition-all duration-300 hover:shadow-2xl hover:scale-105">
            <div className="relative h-64 w-full flex">
                <img src={workflow.beforeImageUrl} alt="Before" className="w-1/2 h-full object-cover" />
                <div className="absolute top-0 left-1/2 w-0.5 h-full bg-white/50 z-10"></div>
                <img src={workflow.afterImageUrl} alt="After" className="w-1/2 h-full object-cover" />
                
                <div className="absolute top-4 left-4 flex items-center gap-2">
                     <span className="bg-white/10 backdrop-blur-md text-white text-xs font-semibold px-3 py-1.5 rounded-full border border-white/20">
                        {workflow.creator}
                    </span>
                    {workflow.isVerified && (
                        <span className="flex items-center gap-1.5 bg-green-500/20 backdrop-blur-md text-green-300 text-xs font-semibold px-3 py-1.5 rounded-full border border-green-400/30">
                           <CheckBadgeIcon className="w-4 h-4 text-green-400" />
                           Verified
                        </span>
                    )}
                </div>
            </div>

            <div className="p-6 flex-1 flex flex-col justify-between">
                <h3 className="text-xl font-bold text-slate-100">{workflow.title}</h3>
                <Button onClick={onSelect} className="w-full mt-4 py-2.5">
                    Use Workflow
                    <span className="ml-2">→</span>
                </Button>
            </div>
        </div>
    );
};

export default WorkflowCard;
