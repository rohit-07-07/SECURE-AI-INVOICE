import React,{useState,useEffect} from 'react'
import {createRoot} from 'react-dom/client'
import './app.css'

async function api(action,data={},retry=true){
  const form=data instanceof FormData
  const res=await fetch('/api/'+action,{method:'POST',headers:{
    'X-CSRFToken':document.cookie.match(/(?:^|; )csrftoken=([^;]+)/)?.[1]||'',
    ...form?{}:{'Content-Type':'application/json'}},body:form?data:JSON.stringify(data)})
  if(res.status===401 && retry && action!=='login'){
    await api('refresh',{},false)
    return api(action,data,false)
  }
  const body=await res.json().catch(()=>({}))
  if(!res.ok)throw Error(body.error||'Request failed. Reload and try again.')
  return body
}

function Review({row,role,run,reload}){
  const [urls,setUrls]=useState([])
  const [bill,setBill]=useState(row.data.bill)
  const [answer,setAnswer]=useState('')
  const editable=['supplier','clerk'].includes(role)&&!['Approved','Hold'].includes(row.status)
  const ref={id:row.id,version:row.version}
  const preview=()=>run(async()=>setUrls((await api('preview',ref)).urls))
  useEffect(()=>{preview()},[])
  function field(key,i){
    const name=i==null?key:'lines.'+i+'.'+key
    const score=row.data.confidence?.[name]||0
    return <label key={name} className={score<.85?'low':''}>{key} · {Math.round(score*100)}%
      <input required disabled={!editable} value={(i==null?bill:bill.lines[i])[key]} onChange={e=>{
        const next=structuredClone(bill)
        const obj=i==null?next:next.lines[i]
        obj[key]=e.target.value
        setBill(next)
      }}/></label>
  }
  return <section><h2>{row.supplier} / {row.status}</h2>
    <div className="split"><div><button onClick={preview}>Refresh preview</button>
      {urls.map((src,i)=><img key={src} src={src} alt={'Invoice page '+(i+1)}/>)}</div>
      <div><h3>Finance copilot</h3>
      <form onSubmit={e=>{e.preventDefault();const message=e.target.message.value
        run(async()=>{const reply=await api('copilot',{...ref,message});setAnswer(reply.answer);await reload()})}}>
        <input name="message" required placeholder="Read this invoice" aria-label="Copilot request"/><button>Ask copilot</button>
      </form><p>{answer}</p>
      {row.issues.map(issue=><p className="alert" key={issue}>{issue}</p>)}
      {bill&&<form onSubmit={e=>{e.preventDefault();run(async()=>{await api('save',{...ref,bill});await reload()})}}>
        <h3>Review fields</h3><p>Amber fields have less than 85% confidence.</p>
        <div className="fields">{Object.keys(bill).filter(k=>k!=='lines').map(k=>field(k))}</div>
        {bill.lines.map((line,i)=><fieldset key={i}><legend>Item {i+1}</legend><div className="fields">{Object.keys(line).map(k=>field(k,i))}</div></fieldset>)}
        {editable&&<button>Validate and submit</button>}</form>}
        {role==='approver'&&row.status==='Pending'&&<button onClick={()=>run(async()=>{await api('approve',ref);await reload()})}>Approve invoice</button>}
      </div></div></section>
}

function App(){
  const [workspace,setWorkspace]=useState(null),[selected,select]=useState(null)
  const [busy,setBusy]=useState(false),[error,setError]=useState(''),[events,setEvents]=useState([])
  async function run(fn){
    setBusy(true);setError('')
    try{await fn()}catch(e){setError(e.message)}finally{setBusy(false)}
  }
  async function reload(){setWorkspace(await api('list'))}
  useEffect(()=>{reload().catch(()=>{})},[])
  const row=workspace?.invoices.find(x=>x.id===selected)
  return <main aria-busy={busy}><header><strong>◩ Folio</strong><span>Invoice workspace</span>
    {workspace&&<><span>{workspace.company} · {workspace.user}</span>
      <button onClick={()=>run(async()=>{await api('logout');location.reload()})}>Sign out</button></>}</header>
    {busy&&<progress/>}{error&&<p role="alert" className="alert">{error}</p>}
    {!workspace?<section className="login"><small>SECURE ACCESS</small><h1>Sign in</h1>
      <form onSubmit={e=>{e.preventDefault();const fields=Object.fromEntries(new FormData(e.target))
        run(async()=>{await api('login',fields);await reload()})}}>
        <label>Username<input name="name" autoComplete="username" required/></label>
        <label>Password<input type="password" name="password" autoComplete="current-password" required/></label>
        <label>Authenticator code for approvers and admins<input name="otp" inputMode="numeric" autoComplete="one-time-code"/></label>
        <button disabled={busy}>Continue →</button></form></section>:
    <><h1>Invoices</h1><p>Demo workspace · Use synthetic invoices only. Never include real payment details.</p>
      {['clerk','supplier'].includes(workspace.role)&&<section><form className="upload" onSubmit={e=>{
          e.preventDefault();const data=new FormData(e.target)
          run(async()=>{const res=await api('upload',data);await reload();select(res.id)})}}>
        {workspace.role==='clerk'&&<select name="supplier" aria-label="Supplier">{workspace.suppliers.map(s=><option key={s}>{s}</option>)}</select>}
        <input type="file" aria-label="Invoice" name="file" required accept=".pdf,.png,.jpg,.jpeg"/>
        <button disabled={busy}>Upload invoice</button></form><small>PDF, JPG or PNG · 5 MB maximum</small></section>}
      <section><button onClick={()=>run(reload)}>Refresh</button>
        {!workspace.invoices.length&&<p>No invoices yet.</p>}
        {workspace.invoices.map(x=><button className="row" key={x.id} onClick={()=>select(x.id)}>
          <b>{x.supplier}</b><span>{x.data.bill?.number||x.id.slice(0,8)}</span>
          <span>{x.data.bill?'₹'+x.data.bill.total:'—'}</span><span>{x.status} · {x.approvals.length} approvals</span></button>)}</section>
      {row&&<Review key={row.id+row.version} {...{row,role:workspace.role,run,reload}}/>}
      {workspace.role==='admin'&&<section><button onClick={()=>run(async()=>setEvents((await api('audit')).events))}>View audit history</button>
      {events.map(e=><p key={e.id}>{e.at} · {e.actor} · {e.action} · {e.target} · {e.result}</p>)}</section>}</>}
  </main>
}
createRoot(document.querySelector('#root')).render(<App/>)
