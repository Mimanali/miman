
import React, { useState } from 'react';
import { Asset } from '../../types';
import Card from '../ui/Card';
import Button from '../ui/Button';
import Modal from '../ui/Modal';
import ProgressRing from '../ui/ProgressRing';
import { ArrowUpTrayIcon, EllipsisVerticalIcon, MagnifyingGlassIcon, Squares2X2Icon, CubeIcon } from '../ui/icons';

interface AssetsPageProps {
  assets: Asset[];
  onAddAsset: (name: string) => void;
}

const AssetsPage: React.FC<AssetsPageProps> = ({ assets, onAddAsset }) => {
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [newAssetName, setNewAssetName] = useState('');

  const handleCreateAsset = () => {
    if (newAssetName.trim()) {
      onAddAsset(newAssetName.trim());
      setNewAssetName('');
      setIsModalOpen(false);
    }
  };

  const AssetCard: React.FC<{ asset: Asset }> = ({ asset }) => (
    <Card className="overflow-hidden group flex flex-col bg-white dark:bg-brand-dark-800 border-slate-200 dark:border-slate-700/80">
      <div className="relative w-full h-56 bg-slate-100 dark:bg-brand-dark-900 flex items-center justify-center">
        {asset.status === 'Processing' ? (
          <div className="flex flex-col items-center text-center text-brand-blue-500 dark:text-brand-blue-400">
            <ProgressRing progress={asset.progress || 0} size={120} strokeWidth={8} />
            <p className="mt-4 text-sm font-medium">Processing...</p>
          </div>
        ) : (
          <img 
            src={asset.thumbnailUrl} 
            alt={asset.name}
            className="w-full h-full object-contain p-4"
          />
        )}
        <button className="absolute top-2 right-2 p-1.5 bg-black/20 dark:bg-brand-dark-900/50 rounded-full text-white dark:text-slate-300 hover:bg-black/40 dark:hover:bg-brand-dark-900/80 dark:hover:text-white opacity-0 group-hover:opacity-100 transition-opacity" aria-label={`Options for ${asset.name}`}>
          <EllipsisVerticalIcon className="w-5 h-5" />
        </button>
      </div>
      <div className="p-4 flex-1 flex flex-col justify-between border-t border-slate-200 dark:border-slate-700/80">
        <div>
          <h3 className="font-semibold text-slate-800 dark:text-slate-200 truncate">{asset.name}</h3>
          <p className="text-sm text-slate-600 dark:text-slate-400">
            {asset.status === 'Completed' ? `${asset.polyCount.toLocaleString()} polygons` : ` `}
          </p>
        </div>
      </div>
    </Card>
  );

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <h1 className="text-3xl font-bold text-slate-900 dark:text-slate-100">Assets</h1>
        <div className="flex items-center gap-2">
            <div className="relative flex-grow">
                <MagnifyingGlassIcon className="absolute left-3 top-1/2 -translate-y-1/2 w-5 h-5 text-slate-400 dark:text-slate-500" />
                <input
                    type="search"
                    placeholder="Search my assets..."
                    className="w-full pl-10 pr-4 py-2 bg-white dark:bg-brand-dark-800 border border-slate-300 dark:border-slate-700 rounded-lg focus:ring-2 focus:ring-brand-blue-500 focus:outline-none transition"
                />
            </div>
            <Button variant="secondary" className="px-3">
                <Squares2X2Icon className="w-5 h-5" />
            </Button>
            <Button onClick={() => setIsModalOpen(true)}>
                <ArrowUpTrayIcon className="w-5 h-5 mr-2" />
                Upload
            </Button>
        </div>
      </div>
      
      {assets.length === 0 ? (
         <div className="flex flex-col items-center justify-center text-center h-96 bg-slate-100 dark:bg-brand-dark-800 rounded-lg border-2 border-dashed border-slate-300 dark:border-slate-700">
            <CubeIcon className="w-20 h-20 text-slate-400 dark:text-slate-600 mb-4" />
            <h2 className="text-xl font-semibold text-slate-700 dark:text-slate-300">No 3D Assets Yet</h2>
            <p className="text-slate-500 dark:text-slate-500 mt-2">Upload your models to get started.</p>
        </div>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-6">
            {assets.map((asset) => (
                <AssetCard key={asset.id} asset={asset} />
            ))}
        </div>
      )}


      <Modal title="Upload New Asset" isOpen={isModalOpen} onClose={() => setIsModalOpen(false)}>
        <div className="space-y-4">
          <div>
            <label htmlFor="assetName" className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-2">
              Asset Name
            </label>
            <input
              type="text"
              id="assetName"
              value={newAssetName}
              onChange={(e) => setNewAssetName(e.target.value)}
              placeholder="e.g., Vintage Leather Armchair"
              className="w-full bg-slate-50 dark:bg-brand-dark-900 border border-slate-300 dark:border-slate-700 rounded-lg p-2 focus:ring-2 focus:ring-brand-blue-500 focus:outline-none transition"
            />
          </div>
          <div className="border-2 border-dashed border-slate-300 dark:border-slate-600 rounded-lg p-8 text-center hover:border-brand-blue-500 transition-colors cursor-pointer">
            <ArrowUpTrayIcon className="w-10 h-10 mx-auto text-slate-400 dark:text-slate-500"/>
            <p className="mt-2 text-sm text-slate-500 dark:text-slate-400">Drag & drop or click to upload</p>
            <p className="text-xs text-slate-400 dark:text-slate-500">FBX, OBJ, GLB up to 100MB</p>
          </div>
          <div className="flex justify-end gap-3 pt-2">
            <Button variant="secondary" onClick={() => setIsModalOpen(false)}>Cancel</Button>
            <Button onClick={handleCreateAsset}>Create Asset</Button>
          </div>
        </div>
      </Modal>
    </div>
  );
};

export default AssetsPage;