import { useState } from 'react'
export function syncDisclosure(event,setOpen) {
  // Ignore toggle events from a nested disclosure.
  if(event.target===event.currentTarget)setOpen(event.currentTarget.open)
}
// open/onOpenChange を渡すと制御モード（結果ページの行全体タップ用）。渡さなければ従来どおり内部 state。
export default function Disclosure({label,children,className='',initialOpen=false,open:controlledOpen,onOpenChange}) {
  const [uncontrolled,setOpen]=useState(initialOpen)
  const controlled=controlledOpen!==undefined
  const open=controlled?controlledOpen:uncontrolled
  const onSummaryClick=controlled?event=>{event.preventDefault();onOpenChange?.(!open)}:undefined
  return <details className={`disclosure ${className}`} open={open} onToggle={controlled?undefined:event=>syncDisclosure(event,setOpen)}>
    <summary onClick={onSummaryClick}>{label}</summary>
    {open&&<div className="disclosure-body">{children}</div>}
  </details>
}
