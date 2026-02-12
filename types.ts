
import { ReactNode } from 'react';

export interface User {
  name: string;
  email: string;
  avatarUrl: string;
  credits: number;
}

export interface Project {
  id: string;
  name:string;
  lastUpdated: string;
  thumbnailUrl: string;
}

export interface AITool {
    id: string;
    name: string;
    description: string;
    icon?: ReactNode; // Made icon optional as it's not used in the new card
    category: string;
    thumbnailUrl: string;
    cost: number | 'Free';
    isStudio?: boolean;
}

export interface Workflow {
  id: string;
  title: string;
  creator: string;
  isVerified: boolean;
  beforeImageUrl: string;
  afterImageUrl: string;
}

export interface Render {
  id: string;
  url: string;
  inputUrl?: string; // URL of the original user-uploaded image
  type: 'image' | 'video';
  prompt: string;
  toolName: string;
  createdAt: Date;
}

export interface Asset {
  id: string;
  name: string;
  thumbnailUrl: string;
  polyCount: number;
  status: 'Completed' | 'Processing';
  progress?: number;
}
