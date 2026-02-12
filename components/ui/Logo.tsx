
import React from 'react';

export const Logo: React.FC<React.SVGProps<SVGSVGElement>> = (props) => (
  <svg 
    viewBox="0 0 100 88" 
    fill="none" 
    xmlns="http://www.w3.org/2000/svg"
    {...props}
  >
    <path 
      d="M0 88L25 0L50 44L75 0L100 88H80L62.5 33L50 55L37.5 33L20 88H0Z" 
      fill="currentColor" 
    />
  </svg>
);
