
import React from 'react';
import { Render } from '../../types';
import Card from '../ui/Card';
import { PhotoIcon, PlayCircleIcon } from '../ui/icons';
import ImageCompareSlider from '../ui/ImageCompareSlider';

interface RendersPageProps {
  renders: Render[];
}

const RendersPage: React.FC<RendersPageProps> = ({ renders }) => {
  return (
    <div className="space-y-8">
      <h1 className="text-3xl font-bold text-slate-900 dark:text-slate-100">Renders</h1>

      {renders.length === 0 ? (
        <div className="flex flex-col items-center justify-center text-center h-96 bg-slate-100 dark:bg-brand-dark-800 rounded-lg border-2 border-dashed border-slate-300 dark:border-slate-700">
            <PhotoIcon className="w-20 h-20 text-slate-400 dark:text-slate-600 mb-4" />
            <h2 className="text-xl font-semibold text-slate-700 dark:text-slate-300">No Renders Yet</h2>
            <p className="text-slate-500 dark:text-slate-500 mt-2">Your generated images and videos will appear here.</p>
            <p className="text-slate-500 dark:text-slate-500">Go to an AI tool to start creating.</p>
        </div>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-6">
          {renders.map((render) => (
            <Card key={render.id} className="overflow-hidden group flex flex-col p-0">
              <div className="relative w-full h-56 bg-slate-100 dark:bg-brand-dark-900">
                {render.type === 'image' && render.inputUrl ? (
                    <ImageCompareSlider beforeImage={render.inputUrl} afterImage={render.url} />
                ) : render.type === 'image' ? (
                  <img 
                    src={render.url} 
                    alt={render.prompt}
                    className="w-full h-full object-contain"
                  />
                ) : (
                  <>
                    <video 
                      src={render.url}
                      className="w-full h-full object-contain"
                      preload="metadata"
                      muted
                      loop
                      onMouseOver={e => e.currentTarget.play()}
                      onMouseOut={e => e.currentTarget.pause()}
                    />
                    <div className="absolute inset-0 bg-black/30 flex items-center justify-center opacity-0 group-hover:opacity-100 transition-opacity duration-300 pointer-events-none">
                      <PlayCircleIcon className="w-16 h-16 text-white/80" />
                    </div>
                  </>
                )}
                 <div className="absolute top-0 left-0 bg-black/50 dark:bg-brand-dark-900/50 backdrop-blur-sm text-white text-xs font-semibold px-2 py-1 m-2 rounded-full">
                    {render.type === 'video' ? 'Video' : 'Image'}
                 </div>
              </div>
              <div className="p-4 flex-1 flex flex-col justify-between border-t border-slate-200 dark:border-slate-700/50">
                <div>
                  <p className="text-sm text-slate-700 dark:text-slate-300 line-clamp-3" title={render.prompt}>
                    {render.prompt || 'No prompt provided'}
                  </p>
                </div>
                <div className="mt-4 flex items-center justify-between text-xs text-slate-500 dark:text-slate-500">
                    <span>{render.toolName}</span>
                    <time dateTime={render.createdAt.toISOString()}>
                      {render.createdAt.toLocaleString(undefined, { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit'})}
                    </time>
                </div>
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
};

export default RendersPage;
