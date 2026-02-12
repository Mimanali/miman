
import React from 'react';
import { Project, AITool, User, Asset, Workflow, Render } from './types';
import { BuildingOfficeIcon, HomeIcon, PhotoIcon, SparklesIcon, ArrowsRightLeftIcon, QueueListIcon, CubeIcon, FilmIcon } from './components/ui/icons';


export const MOCK_USER: User = {
  name: 'Abdelali Miman',
  email: 'abdelali.miman@miman.design',
  avatarUrl: 'https://picsum.photos/seed/user/100/100',
  credits: 1250,
};

export const EXTERIOR_AI_TOOL: AITool = {
    id: 'exterior-ai',
    name: 'Exterior AI',
    description: 'Render or redesign your exterior designs in seconds. Just upload a photo or sketch and see the magic in...',
    category: 'Rendering',
    thumbnailUrl: 'https://images.unsplash.com/photo-1580587771525-78b9dba3b914?q=80&w=2874&auto=format&fit=crop&ixlib=rb-4.0.3&ixid=M3wxMjA3fDB8MHxwaG90by1wYWdlfHx8fGVufDB8fHx8fA%3D%3D',
    cost: 10,
};

export const AI_TOOLS: AITool[] = [
    {
        id: 'studio',
        name: 'Studio',
        description: 'The all-in-one editor for all the tools.',
        category: 'Workspace',
        thumbnailUrl: 'https://images.unsplash.com/photo-1555022689-f5383e49e612?q=80&w=2940&auto=format&fit=crop&ixlib=rb-4.0.3&ixid=M3wxMjA3fDB8MHxwaG90by1wYWdlfHx8fGVufDB8fHx8fA%3D%3D',
        cost: 0,
        isStudio: true,
    },
    EXTERIOR_AI_TOOL,
    {
        id: 'interior-ai',
        name: 'Interior AI',
        description: 'Upload a sketch or model to redesign your interior space with more than 20 unique styles.',
        category: 'Rendering',
        thumbnailUrl: 'https://images.unsplash.com/photo-1618220179428-22790b461013?q=80&w=3027&auto=format&fit=crop&ixlib=rb-4.0.3&ixid=M3wxMjA3fDB8MHxwaG90by1wYWdlfHx8fGVufDB8fHx8fA%3D%3D',
        cost: 10,
    },
    {
        id: 'render-enhancer',
        name: 'Render Enhancer',
        description: 'Enhance Lumion, Enscape, Vray, SketchUp or Revit renders & improve low quality renders.',
        category: 'Post-Production',
        thumbnailUrl: 'https://images.unsplash.com/photo-1540551079-a937566373b5?q=80&w=2874&auto=format&fit=crop&ixlib=rb-4.0.3&ixid=M3wxMjA3fDB8MHxwaG90by1wYWdlfHx8fGVufDB8fHx8fA%3D%3D',
        cost: 10,
    },
    {
        id: 'upscaler',
        name: 'AI Upscaler',
        description: 'Upscale your low-resolution images up to 4K, adding realistic details and clarity. Perfect for final touches.',
        category: 'Post-Production',
        thumbnailUrl: 'https://images.unsplash.com/photo-1634017839464-5c339211835c?q=80&w=2832&auto=format&fit=crop&ixlib=rb-4.0.3&ixid=M3wxMjA3fDB8MHxwaG90by1wYWdlfHx8fGVufDB8fHx8fA%3D%3D',
        cost: 5,
    },
    {
        id: 'style-transfer',
        name: 'Style Transfer',
        description: 'Apply the style from reference image to your input render.',
        category: 'Conceptual',
        thumbnailUrl: 'https://images.unsplash.com/photo-1616046229478-9901c5536a45?q=80&w=2960&auto=format&fit=crop&ixlib=rb-4.0.3&ixid=M3wxMjA3fDB8MHxwaG90by1wYWdlfHx8fGVufDB8fHx8fA%3D%3D',
        cost: 10,
    },
    {
        id: 'virtual-staging',
        name: 'Virtual Staging',
        description: 'Reimagine your home with AI-powered Virtual Staging. Upload a photo, select a style, and transform interiors...',
        category: 'Real Estate',
        thumbnailUrl: 'https://images.unsplash.com/photo-1615875605825-5eb9bb5c6836?q=80&w=2960&auto=format&fit=crop&ixlib=rb-4.0.3&ixid=M3wxMjA3fDB8MHxwaG90by1wYWdlfHx8fGVufDB8fHx8fA%3D%3D',
        cost: 10,
    },
     {
        id: 'prompt-generator',
        name: 'Arch-Prompt',
        description: 'Generate professional prompts ready to use to render the best results for your designs.',
        category: 'Utility',
        thumbnailUrl: 'https://images.unsplash.com/photo-1582719202047-96d5b882191a?q=80&w=2938&auto=format&fit=crop&ixlib=rb-4.0.3&ixid=M3wxMjA3fDB8MHxwaG90by1wYWdlfHx8fGVufDB8fHx8fA%3D%3D',
        cost: 'Free',
    },
    {
        id: 'image-animator',
        name: 'Video AI Animation',
        description: 'Turn your designs into a 10 seconds animation in 1080p resolution with 1-click.',
        category: 'Animation',
        thumbnailUrl: 'https://images.unsplash.com/photo-1555041469-a586c61ea9bc?q=80&w=2940&auto=format&fit=crop&ixlib=rb-4.0.3&ixid=M3wxMjA3fDB8MHxwaG90by1wYWdlfHx8fGVufDB8fHx8fA%3D%3D',
        cost: 100,
    },
];

export const MOCK_PROJECTS: Project[] = [
    {
        id: 'proj-1',
        name: 'Downtown Skyscraper Concept',
        lastUpdated: '2 hours ago',
        thumbnailUrl: 'https://picsum.photos/seed/project1/400/300'
    },
    {
        id: 'proj-2',
        name: 'Lakeside Residential Villa',
        lastUpdated: '1 day ago',
        thumbnailUrl: 'https://picsum.photos/seed/project2/400/300'
    },
    {
        id: 'proj-3',
        name: 'Minimalist Office Interior',
        lastUpdated: '3 days ago',
        thumbnailUrl: 'https://picsum.photos/seed/project3/400/300'
    },
    {
        id: 'proj-4',
        name: 'Community Arts Center',
        lastUpdated: '1 week ago',
        thumbnailUrl: 'https://picsum.photos/seed/project4/400/300'
    }
];

export const MOCK_ASSETS: Asset[] = [
    {
        id: 'asset-1',
        name: 'Dental Chair Setup',
        thumbnailUrl: 'https://i.imgur.com/K5a2z7w.png',
        polyCount: 518312,
        status: 'Completed',
    },
    {
        id: 'asset-2',
        name: 'Geometric Elegance Door',
        thumbnailUrl: 'https://i.imgur.com/L13iUr8.png',
        polyCount: 124588,
        status: 'Completed',
    },
    {
        id: 'asset-3',
        name: 'Vintage Leather Armchair',
        thumbnailUrl: 'https://i.imgur.com/e3a81sI.png',
        polyCount: 78240,
        status: 'Completed',
    },
    {
        id: 'asset-4',
        name: 'Concept Spaceship Cockpit',
        thumbnailUrl: 'https://i.imgur.com/5V36S4s.png',
        polyCount: 890123,
        status: 'Processing',
        progress: 65,
    }
];

export const MOCK_WORKFLOWS: Workflow[] = [
    {
        id: 'wf-1',
        title: 'Pro Exterior Render - ...',
        creator: 'mnml.ai',
        isVerified: true,
        beforeImageUrl: 'https://i.imgur.com/bvtC3p3.jpeg',
        afterImageUrl: 'https://i.imgur.com/1I405AI.jpeg',
    },
    {
        id: 'wf-2',
        title: 'Interior Render Workflow',
        creator: 'mnml.ai',
        isVerified: true,
        beforeImageUrl: 'https://i.imgur.com/8SkHeuH.jpeg',
        afterImageUrl: 'https://i.imgur.com/rS2RK3C.jpeg',
    },
    {
        id: 'wf-3',
        title: 'Cinematic Exterior AI...',
        creator: 'mnml.ai',
        isVerified: true,
        beforeImageUrl: 'https://i.imgur.com/2mU3V0D.jpeg',
        afterImageUrl: 'https://i.imgur.com/tC3GZ28.jpeg',
    }
];

export const MOCK_RENDERS: Render[] = [
    {
        id: 'render-1',
        url: 'https://i.imgur.com/rS2RK3C.jpeg',
        inputUrl: 'https://i.imgur.com/8SkHeuH.jpeg',
        type: 'image',
        prompt: 'A cozy and modern living room with a large window and a comfortable sofa.',
        toolName: 'Interior AI',
        createdAt: new Date(Date.now() - 3600 * 1000 * 2), // 2 hours ago
    },
    {
        id: 'render-2',
        url: 'https://i.imgur.com/1I405AI.jpeg',
        inputUrl: 'https://i.imgur.com/bvtC3p3.jpeg',
        type: 'image',
        prompt: 'A modern skyscraper with a glass facade, reflecting the sunset.',
        toolName: 'Exterior AI',
        createdAt: new Date(Date.now() - 3600 * 1000 * 8), // 8 hours ago
    },
];
