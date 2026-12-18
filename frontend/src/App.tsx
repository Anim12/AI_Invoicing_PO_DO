import { useEffect, useState } from 'react'
import { Archive, Boxes, ChevronRight, LayoutDashboard, MessageSquare, PackageCheck, Settings, ShoppingCart, Sparkles } from 'lucide-react'

const API = 'http://localhost:8000/api/v1'
type Item = { id: number; sku: string; name: string; stock_quantity: number; unit_price: string; tax_code: string }

export default function App() {
  const [active, setActive] = useState('Dashboard')
  const [items, setItems] = useState<Item[]>([])
  const [message, setMessage] = useState('')

  useEffect(() => { fetch(`${API}/inventory-items`, { headers: { 'X-Organization-ID': '1' } }).then(r => r.ok ? r.json() : []).then(setItems).catch(() => setItems([])) }, [])

  const nav = [
    ['Dashboard', LayoutDashboard], ['Inventory', Boxes], ['Cart', ShoppingCart], ['Conversations', MessageSquare], ['Documents', Archive], ['Settings', Settings]
  ] as const

  return <div className="shell">
    <aside>
      <div className="brand"><div className="brand-mark">I</div><span>Invoice<span>Flow</span></span></div>
      <nav>{nav.map(([label, Icon]) => <button key={label} className={active === label ? 'active' : ''} onClick={() => setActive(label)}><Icon size={18}/>{label}</button>)}</nav>
      <div className="profile"><div className="avatar">AK</div><div><strong>Arjun Kapoor</strong><small>Administrator</small></div></div>
    </aside>

    <main>
      <header><div><p>Wednesday, November 26</p><h1>{active}</h1></div><button className="primary" onClick={() => setActive('Conversations')}><Sparkles size={17}/> Generate with AI</button></header>

      {active === 'Dashboard' && <><section className="metrics">
        <Metric label="Total documents" value="48" detail="+12 this month" />
        <Metric label="Pending approval" value="6" detail="2 need attention" />
        <Metric label="Revenue issued" value="₹2.48L" detail="This month" />
        <Metric label="Stock alerts" value="3" detail="Below threshold" warn />
      </section>
      <section className="grid"><div className="panel"><div className="panel-head"><h2>Recent documents</h2><button>View all <ChevronRight size={16}/></button></div>
        {[['INV-26112026-0001','Acme Supplies','Invoice','₹84,500','Issued'],['PO-26112026-0002','Global Parts Ltd','Purchase order','₹32,100','Approved'],['DO-26112026-0003','Acme Supplies','Delivery order','—','Reviewed']].map(r => <div className="doc-row" key={r[0]}><div className="doc-icon"><PackageCheck size={18}/></div><div className="doc-name"><strong>{r[0]}</strong><small>{r[1]}</small></div><span>{r[2]}</span><strong>{r[3]}</strong><em>{r[4]}</em></div>)}
      </div><div className="panel quick"><h2>Quick actions</h2><button onClick={() => setActive('Inventory')}><Boxes/><div><strong>Manage inventory</strong><small>Add or update stock</small></div><ChevronRight/></button><button onClick={() => setActive('Cart')}><ShoppingCart/><div><strong>New cart</strong><small>Start a customer order</small></div><ChevronRight/></button><button onClick={() => setActive('Conversations')}><MessageSquare/><div><strong>AI conversation</strong><small>Create a document draft</small></div><ChevronRight/></button></div></section></>}

      {active === 'Inventory' && <section className="panel"><div className="panel-head"><h2>Inventory items</h2><button className="primary">Add item</button></div>{items.length ? items.map(i => <div className="doc-row" key={i.id}><div className="doc-name"><strong>{i.name}</strong><small>{i.sku}</small></div><span>{i.stock_quantity} in stock</span><strong>₹{i.unit_price}</strong></div>) : <div className="empty">No inventory items yet. Add stock from the API or seed the database.</div>}</section>}

      {active === 'Conversations' && <section className="chat panel"><div className="chat-top"><div className="assistant"><Sparkles size={18}/></div><div><strong>Document Assistant</strong><small>AI suggestions are separate from server calculations</small></div></div><div className="chat-body"><div className="bubble">I can help draft an invoice, purchase order, or delivery order. Select a cart or describe what you need.</div></div><div className="chat-input"><input value={message} onChange={e => setMessage(e.target.value)} placeholder="Ask to draft an invoice or revise notes…"/><button onClick={() => setMessage('')}><ChevronRight/></button></div></section>}

      {['Cart','Documents','Settings'].includes(active) && <section className="panel empty"><h2>{active}</h2><p>This workspace is ready for the {active.toLowerCase()} workflow.</p></section>}
    </main>
  </div>
}

function Metric({label,value,detail,warn=false}:{label:string,value:string,detail:string,warn?:boolean}) {
  return <div className="metric"><p>{label}</p><strong>{value}</strong><small className={warn ? 'warn' : ''}>{detail}</small></div>
}
