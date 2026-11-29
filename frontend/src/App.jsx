import { useEffect, useRef, useState } from 'react'
import './App.css'

const API_URL = (import.meta.env.VITE_API_URL || 'http://localhost:8000').replace(/\/$/, '')
const INITIAL_INVOICE_ID = (() => {
  const match = window.location.hash.match(/^#\/invoices\/(\d+)$/)
  return match ? Number(match[1]) : null
})()

const STATUS_LABELS = {
  ready_to_approve: 'Ready to approve',
  approve_with_deduction: 'Approve with deduction',
  dispute_recommended: 'Dispute recommended',
  needs_review: 'Needs review',
  duplicate: 'Duplicate',
}

const INVOICE_FIELDS = [
  ['Invoice number', 'invoice_no'],
  ['Invoice date', 'invoice_date'],
  ['Vendor', 'vendor'],
  ['PO number', 'po_no'],
  ['Shipment ID', 'shipment_id'],
  ['Quantity', 'quantity'],
  ['Unit rate', 'unit_rate', 'money'],
  ['Line haul', 'line_haul', 'money'],
  ['Fuel surcharge', 'fuel', 'money'],
  ['Other charge', 'other_charge', 'money'],
  ['Subtotal', 'subtotal', 'money'],
  ['GST', 'gst', 'money'],
  ['Invoice total', 'total', 'money'],
  ['Amount at risk', 'amount_at_risk', 'money'],
  ['Suggested payable', 'payable_amount', 'money'],
  ['Vendor note', 'note'],
  ['Source file', 'file_name'],
  ['Added on', 'created_at', 'date'],
]

const SHIPMENT_FIELDS = [
  ['Case ID', 'case_id'],
  ['Vendor', 'vendor'],
  ['PO number', 'po_no'],
  ['Shipment ID', 'shipment_id'],
  ['PO unit rate', 'po_rate', 'money'],
  ['Invoice unit rate', 'invoice_rate', 'money'],
  ['PO quantity', 'po_qty'],
  ['Invoice quantity', 'invoice_qty'],
  ['Received quantity', 'received_qty'],
  ['Damaged quantity', 'damaged_qty'],
  ['PO due time', 'po_due_time', 'date'],
  ['Carrier delivery', 'carrier_time', 'date'],
  ['Receiver delivery', 'receiver_time', 'date'],
  ['Line haul', 'line_haul', 'money'],
  ['Fuel', 'fuel', 'money'],
  ['Other charge', 'other_charge', 'money'],
  ['GST', 'gst', 'money'],
  ['Record note', 'note'],
]

function money(value) {
  return new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    maximumFractionDigits: 2,
  }).format(Number(value || 0))
}

function dateTime(value) {
  if (!value) return '—'
  const parsed = new Date(value)
  if (Number.isNaN(parsed.getTime())) return value
  return new Intl.DateTimeFormat('en-IN', {
    dateStyle: 'medium',
    timeStyle: value.includes('T') ? 'short' : undefined,
  }).format(parsed)
}

function valueFor(record, key, type) {
  const value = record?.[key]
  if (value === null || value === undefined || value === '') return '—'
  if (type === 'money') return money(value)
  if (type === 'date') return dateTime(value)
  return String(value)
}

function statusLabel(status) {
  return STATUS_LABELS[status] || status?.replaceAll('_', ' ') || 'Unknown'
}

function StatusBadge({ status }) {
  return <span className={`status status--${status}`}>{statusLabel(status)}</span>
}

function Icon({ name }) {
  const paths = {
    upload: <><path d="M12 16V4"/><path d="m7 9 5-5 5 5"/><path d="M5 20h14"/></>,
    arrow: <><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></>,
    back: <><path d="m15 18-6-6 6-6"/><path d="M9 12h10"/></>,
    file: <><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8Z"/><path d="M14 2v6h6"/><path d="M8 13h8M8 17h8"/></>,
    alert: <><path d="M10.3 2.9 1.8 17a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 2.9a2 2 0 0 0-3.4 0Z"/><path d="M12 9v4M12 17h.01"/></>,
    check: <><path d="M20 6 9 17l-5-5"/></>,
    open: <><path d="M15 3h6v6M10 14 21 3"/><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/></>,
  }
  return <svg className="icon" viewBox="0 0 24 24" aria-hidden="true">{paths[name]}</svg>
}

async function api(path, options) {
  const response = await fetch(`${API_URL}${path}`, options)
  if (!response.ok) {
    const body = await response.json().catch(() => ({}))
    throw new Error(body.detail || 'Something went wrong. Please try again.')
  }
  return response.json()
}

function Header({ onDashboard, onUpload, uploading }) {
  return (
    <header className="topbar">
      <button className="brand" onClick={onDashboard} aria-label="Go to invoice dashboard">
        <span className="brand__mark"><Icon name="file" /></span>
        <span>
          <strong>Invoice Desk</strong>
          <small>Review dashboard</small>
        </span>
      </button>
      <button className="button button--primary" onClick={onUpload} disabled={uploading}>
        <Icon name="upload" />
        {uploading ? 'Uploading…' : 'Upload invoice'}
      </button>
    </header>
  )
}

function Dashboard({ invoices, loading, error, onOpen }) {
  const issueTotal = invoices.reduce((total, item) => total + item.issue_count, 0)
  const clearCount = invoices.filter((item) => item.issue_count === 0).length

  return (
    <main className="page dashboard">
      <section className="page-heading">
        <div>
          <p className="eyebrow">Invoice overview</p>
          <h1>All invoices</h1>
          <p>Open an invoice to see its full data and every detected problem.</p>
        </div>
        <div className="summary" aria-label="Invoice summary">
          <div><strong>{invoices.length}</strong><span>Total invoices</span></div>
          <div><strong>{issueTotal}</strong><span>Problems found</span></div>
          <div><strong>{clearCount}</strong><span>Without problems</span></div>
        </div>
      </section>

      {error && <div className="notice notice--error">{error}</div>}

      <section className="panel invoice-panel">
        <div className="panel__heading">
          <div>
            <h2>Invoices</h2>
            <p>{loading ? 'Loading invoices…' : `${invoices.length} invoice${invoices.length === 1 ? '' : 's'} in the dashboard`}</p>
          </div>
        </div>

        {loading ? (
          <div className="empty-state"><span className="spinner" />Loading invoice data…</div>
        ) : invoices.length === 0 ? (
          <div className="empty-state">
            <span className="empty-state__icon"><Icon name="file" /></span>
            <h3>No invoices yet</h3>
            <p>Upload a PDF invoice to add it to the dashboard.</p>
          </div>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Invoice</th>
                  <th>Vendor</th>
                  <th>Date</th>
                  <th>Total</th>
                  <th>Problems</th>
                  <th>Status</th>
                  <th><span className="sr-only">Open</span></th>
                </tr>
              </thead>
              <tbody>
                {invoices.map((invoice) => (
                  <tr key={invoice.id} onClick={() => onOpen(invoice.id)} tabIndex="0" onKeyDown={(event) => {
                    if (event.key === 'Enter' || event.key === ' ') onOpen(invoice.id)
                  }}>
                    <td><strong>{invoice.invoice_no}</strong><small>PO {invoice.po_no || '—'}</small></td>
                    <td>{invoice.vendor}</td>
                    <td>{invoice.invoice_date || '—'}</td>
                    <td className="money">{money(invoice.total)}</td>
                    <td>
                      <span className={invoice.issue_count ? 'issue-count issue-count--bad' : 'issue-count'}>
                        {invoice.issue_count ? <Icon name="alert" /> : <Icon name="check" />}
                        {invoice.issue_count}
                      </span>
                    </td>
                    <td><StatusBadge status={invoice.status} /></td>
                    <td><button className="row-button" aria-label={`Open invoice ${invoice.invoice_no}`}><Icon name="arrow" /></button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </main>
  )
}

function FieldGrid({ record, fields }) {
  return (
    <dl className="field-grid">
      {fields.map(([label, key, type]) => (
        <div className={key === 'note' || key === 'file_name' ? 'field field--wide' : 'field'} key={key}>
          <dt>{label}</dt>
          <dd>{valueFor(record, key, type)}</dd>
        </div>
      ))}
    </dl>
  )
}

function InvoiceDetail({ data, loading, error, onBack }) {
  if (loading) return <main className="page"><div className="empty-state"><span className="spinner" />Loading invoice details…</div></main>
  if (error) return <main className="page"><button className="back-link" onClick={onBack}><Icon name="back" />Back to invoices</button><div className="notice notice--error">{error}</div></main>
  if (!data) return null

  const { invoice, shipment, findings } = data
  return (
    <main className="page detail-page">
      <button className="back-link" onClick={onBack}><Icon name="back" />Back to invoices</button>

      <section className="detail-hero">
        <div>
          <p className="eyebrow">Invoice detail</p>
          <div className="detail-hero__title">
            <h1>{invoice.invoice_no}</h1>
            <StatusBadge status={invoice.status} />
          </div>
          <p>{invoice.vendor} · {invoice.invoice_date || 'No invoice date'}</p>
        </div>
        <a className="button button--secondary" href={`${API_URL}/invoices/${invoice.id}/pdf`} target="_blank" rel="noreferrer">
          <Icon name="open" />Open original PDF
        </a>
      </section>

      <section className={`problems-summary ${findings.length ? 'problems-summary--alert' : 'problems-summary--clear'}`}>
        <span className="problems-summary__icon"><Icon name={findings.length ? 'alert' : 'check'} /></span>
        <div>
          <strong>{findings.length ? `${findings.length} problem${findings.length === 1 ? '' : 's'} detected` : 'No problems detected'}</strong>
          <p>{findings.length ? `${money(invoice.amount_at_risk)} is currently marked as at risk.` : 'This invoice passed all configured checks.'}</p>
        </div>
      </section>

      <section className="panel detail-section">
        <div className="panel__heading"><div><h2>Invoice information</h2><p>All values extracted from the uploaded PDF</p></div></div>
        <FieldGrid record={invoice} fields={INVOICE_FIELDS} />
      </section>

      <section className="panel detail-section">
        <div className="panel__heading"><div><h2>Detected problems</h2><p>Checks against purchase order, shipment, pricing, tax, and delivery rules</p></div><span className="count-badge">{findings.length}</span></div>
        {findings.length === 0 ? (
          <div className="all-clear"><Icon name="check" /><div><strong>All checks passed</strong><p>No discrepancies were found for this invoice.</p></div></div>
        ) : (
          <div className="findings">
            {findings.map((finding, index) => (
              <article className={`finding finding--${finding.severity}`} key={finding.id}>
                <div className="finding__number">{String(index + 1).padStart(2, '0')}</div>
                <div className="finding__content">
                  <div className="finding__topline">
                    <span className="finding__type">{finding.type.replaceAll('_', ' ')}</span>
                    <span className={`severity severity--${finding.severity}`}>{finding.severity}</span>
                  </div>
                  <h3>{finding.message}</h3>
                  <div className="finding__meta">
                    {Number(finding.amount) !== 0 && <div><span>Amount</span><strong>{money(finding.amount)}</strong></div>}
                    {finding.rule && <div><span>Rule</span><p>{finding.rule}</p></div>}
                    {finding.evidence && <div><span>Evidence</span><p>{finding.evidence}</p></div>}
                  </div>
                </div>
              </article>
            ))}
          </div>
        )}
      </section>

      <section className="panel detail-section">
        <div className="panel__heading"><div><h2>Shipment and PO record</h2><p>Reference information used to check this invoice</p></div></div>
        {shipment ? <FieldGrid record={shipment} fields={SHIPMENT_FIELDS} /> : <div className="all-clear all-clear--muted"><Icon name="alert" /><div><strong>No matching shipment record</strong><p>Reference data was not found for this invoice number.</p></div></div>}
      </section>
    </main>
  )
}

function App() {
  const [invoices, setInvoices] = useState([])
  const [selectedId, setSelectedId] = useState(INITIAL_INVOICE_ID)
  const [detail, setDetail] = useState(null)
  const [loading, setLoading] = useState(true)
  const [detailLoading, setDetailLoading] = useState(Boolean(INITIAL_INVOICE_ID))
  const [uploading, setUploading] = useState(false)
  const [error, setError] = useState('')
  const [detailError, setDetailError] = useState('')
  const inputRef = useRef(null)

  async function loadInvoices() {
    setLoading(true)
    setError('')
    try {
      setInvoices(await api('/invoices'))
    } catch (requestError) {
      setError(requestError.message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    let cancelled = false
    api('/invoices')
      .then((items) => { if (!cancelled) setInvoices(items) })
      .catch((requestError) => { if (!cancelled) setError(requestError.message) })
      .finally(() => { if (!cancelled) setLoading(false) })
    return () => { cancelled = true }
  }, [])

  useEffect(() => {
    const onHashChange = () => {
      const match = window.location.hash.match(/^#\/invoices\/(\d+)$/)
      const nextId = match ? Number(match[1]) : null
      setDetail(null)
      setDetailError('')
      setDetailLoading(Boolean(nextId))
      setSelectedId(nextId)
    }
    window.addEventListener('hashchange', onHashChange)
    return () => window.removeEventListener('hashchange', onHashChange)
  }, [])

  useEffect(() => {
    if (!selectedId) return undefined
    let cancelled = false
    api(`/invoices/${selectedId}`)
      .then((result) => { if (!cancelled) setDetail(result) })
      .catch((requestError) => { if (!cancelled) setDetailError(requestError.message) })
      .finally(() => { if (!cancelled) setDetailLoading(false) })
    return () => { cancelled = true }
  }, [selectedId])

  function showDashboard() {
    window.location.hash = ''
    setDetail(null)
    setDetailError('')
    setDetailLoading(false)
    setSelectedId(null)
  }

  function openInvoice(id) {
    setDetail(null)
    setDetailError('')
    setDetailLoading(true)
    window.location.hash = `/invoices/${id}`
  }

  async function uploadFile(event) {
    const file = event.target.files?.[0]
    event.target.value = ''
    if (!file) return

    setUploading(true)
    setError('')
    const form = new FormData()
    form.append('file', file)
    try {
      const result = await api('/invoices/upload', { method: 'POST', body: form })
      await loadInvoices()
      openInvoice(result.invoice.id)
    } catch (requestError) {
      setError(requestError.message)
      showDashboard()
    } finally {
      setUploading(false)
    }
  }

  return (
    <div className="app-shell">
      <Header onDashboard={showDashboard} onUpload={() => inputRef.current?.click()} uploading={uploading} />
      <input ref={inputRef} className="sr-only" type="file" accept="application/pdf,.pdf" onChange={uploadFile} />
      {selectedId ? (
        <InvoiceDetail data={detail} loading={detailLoading} error={detailError} onBack={showDashboard} />
      ) : (
        <Dashboard invoices={invoices} loading={loading} error={error} onOpen={openInvoice} />
      )}
    </div>
  )
}

export default App
