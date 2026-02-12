
import React from 'react';

interface CardProps extends React.HTMLAttributes<HTMLDivElement> {
  children: React.ReactNode;
}

const Card: React.FC<CardProps> = ({ children, className, ...props }) => {
  return (
    <div
      className={`bg-white dark:bg-brand-dark-800 border border-slate-200 dark:border-slate-700/50 rounded-lg shadow-sm dark:shadow-lg transition-all duration-300 hover:border-brand-blue-500 dark:hover:border-brand-blue-600 hover:shadow-md dark:hover:shadow-brand-blue-600/10 ${className}`}
      {...props}
    >
      {children}
    </div>
  );
};

export default Card;