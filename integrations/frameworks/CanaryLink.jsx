import React from 'react';
import {canaryHref} from './canary-link.mjs';
import './canary-link.css';
export function CanaryLink({recipient, integration, children='Message on Canary ↗'}) {
  return <a className="canary-link" href={canaryHref({recipient,integration})} target="_blank" rel="noopener noreferrer">{children}</a>;
}
