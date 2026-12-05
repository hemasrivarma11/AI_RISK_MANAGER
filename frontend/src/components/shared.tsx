import React, { useEffect } from 'react'
import { Gauge, X } from 'lucide-react'
import { severityClass } from '../lib/api'

export function PageHeading({eyebrow,title,description,action}:{eyebrow:string;title:string;description:string;action?:React.ReactNode}){return <div className="page-heading"><div><div className="eyebrow">{eyebrow}</div><h1>{title}</h1><p>{description}</p></div>{action}</div>}
export function Stat({icon:Icon,label,value,foot,tint}:{icon:typeof Gauge;label:string;value:number;foot:string;tint:string}){return <div className="stat-card"><div className={`stat-icon ${tint}`}><Icon size={18}/></div><div className="stat-label">{label}</div><div className="stat-value">{value}</div><div className="stat-foot">{foot}</div></div>}
export function EmptyState({icon:Icon,title,description,action}:{icon:typeof Gauge;title:string;description:string;action?:React.ReactNode}){return <div className="empty-state"><div className="empty-icon"><Icon size={20}/></div><strong>{title}</strong><p>{description}</p>{action}</div>}
export function SeverityPill({value}:{value:string}){return <span className={`severity-pill ${severityClass(value)}`}><i/>{value}</span>}

export function Modal({title,children,onClose}:{title:string;children:React.ReactNode;onClose:()=>void}){useEffect(()=>{const close=(e:KeyboardEvent)=>{if(e.key==='Escape')onClose()};window.addEventListener('keydown',close);return()=>window.removeEventListener('keydown',close)},[onClose]);return <div className="modal-backdrop" onMouseDown={e=>{if(e.target===e.currentTarget)onClose()}}><div className="modal"><div className="modal-head"><h2>{title}</h2><button className="icon-button" onClick={onClose}><X size={18}/></button></div>{children}</div></div>}

