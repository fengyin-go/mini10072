import { useCallback, useEffect, useMemo, useState } from 'react'

import {
  createEntry,
  downloadEntries,
  moduleMeta,
  newRequestKey,
  runAction as applyAction,
} from '@/api/backend-service'
import { useWorkbenchDetail, useWorkbenchList } from '@/composables/workbench-loaders'
import type { EntryRow } from '@/data/types'

type PendingAction = {
  row: EntryRow
  action: string
  requestKey: string
}

export default function WorkbenchView({ moduleKey }: { moduleKey: string }) {
  const meta = moduleMeta(moduleKey)
  const [filters, setFilters] = useState<Record<string, string>>({})
  const { rows, total, errorMessage, reload, setErrorMessage } = useWorkbenchList(meta, filters)
  const { related, receipts, detailError, expandedId, toggleDetail } = useWorkbenchDetail(meta)
  const [showCreate, setShowCreate] = useState(false)
  const [creating, setCreating] = useState(false)
  const [createValues, setCreateValues] = useState<Record<string, string>>({})
  const [pendingAction, setPendingAction] = useState<PendingAction | null>(null)
  const [actionValues, setActionValues] = useState<Record<string, string>>({})
  const [operator, setOperator] = useState('')
  const [submitting, setSubmitting] = useState(false)

  const filterFields = useMemo(() => meta.fields.slice(0, 3), [meta])
  const stats = useMemo(() => [
    { label: meta.metrics[0], value: total },
    { label: meta.metrics[1], value: rows.filter((row) => row.status === meta.statuses[1]).length },
    {
      label: meta.metrics[2],
      value: rows.filter((row) => row.status === meta.statuses[meta.statuses.length - 1]).length,
    },
  ], [meta, rows, total])

  useEffect(() => {
    void reload()
  }, [reload])

  const openCreate = useCallback(() => {
    setCreateValues(Object.fromEntries(meta.fields.map((field) => [field, ''])))
    setErrorMessage('')
    setShowCreate(true)
  }, [meta.fields, setErrorMessage])

  const openAction = useCallback((action: string, row: EntryRow) => {
    setPendingAction({ row, action, requestKey: newRequestKey(`${row.id}-${action}`) })
    setActionValues({})
    setErrorMessage('')
  }, [setErrorMessage])

  async function submitCreate(event: React.FormEvent) {
    event.preventDefault()
    setCreating(true)
    setErrorMessage('')
    try {
      const result = await createEntry(meta.key, createValues, operator, newRequestKey('new'))
      if (!result.ok) throw new Error(result.message)
      setShowCreate(false)
      await reload()
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : '登记失败')
    } finally {
      setCreating(false)
    }
  }

  async function submitAction(event: React.FormEvent) {
    event.preventDefault()
    if (!pendingAction) return
    setSubmitting(true)
    setErrorMessage('')
    try {
      const result = await applyAction(meta.key, Number(pendingAction.row.id), pendingAction.action, {
        operator,
        expectedVersion: Number(pendingAction.row.version ?? 1),
        requestKey: pendingAction.requestKey,
        values: actionValues,
      })
      if (!result.ok) throw new Error(result.message)
      setPendingAction(null)
      setActionValues({})
      await reload()
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : '操作失败')
    } finally {
      setSubmitting(false)
    }
  }

  async function exportRows() {
    try {
      await downloadEntries(meta.key, filters)
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : '导出失败')
    }
  }

  return (
    <section className="page" data-module={meta.key}>
      <header className="page-head">
        <div>
          <h2>{meta.name}</h2>
          <p className="page-desc">{meta.desc}</p>
        </div>
        <div className="page-actions">
          <label className="operator-field">
            <span>操作人</span>
            <input
              data-testid="operator"
              value={operator}
              placeholder="本次操作人"
              onChange={(event) => setOperator(event.target.value)}
            />
          </label>
          <button className="btn primary" data-testid="open-create" type="button" onClick={openCreate}>
            登记{meta.entity}
          </button>
          <button className="btn" data-testid="export" type="button" onClick={() => void exportRows()}>
            导出{meta.name}清单
          </button>
        </div>
      </header>

      <div className="stat-row">
        {stats.map((item) => (
          <article key={item.label} className="stat-card">
            <span className="stat-label">{item.label}</span>
            <strong className="stat-value">{item.value}</strong>
          </article>
        ))}
      </div>

      <form className="filter-bar" onSubmit={(event) => { event.preventDefault(); void reload() }}>
        {filterFields.map((field) => (
          <label key={field} className="filter-item">
            <span>{field}</span>
            <input
              data-testid={`filter-${field}`}
              value={filters[field] ?? ''}
              placeholder={`按${field}检索`}
              onChange={(event) => setFilters({ ...filters, [field]: event.target.value })}
            />
          </label>
        ))}
        <button className="btn" data-testid="query" type="submit">查询</button>
        <button className="btn ghost" data-testid="reset" type="button" onClick={() => setFilters({})}>
          重置条件
        </button>
      </form>

      <div className="table-scroll"><table className="data-table">
        <thead>
          <tr>
            {meta.fields.map((column) => <th key={column}>{column}</th>)}
            <th>当前状态</th>
            <th>可执行动作</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={String(row.id)} data-testid={`row-${row.id}`} data-status={String(row.status)}>
              {meta.fields.map((column) => <td key={column}>{String(row[column] ?? '—')}</td>)}
              <td>{row.status}</td>
              <td className="row-actions">
                <button className="link" type="button" data-testid={`detail-${row.id}`} onClick={() => void toggleDetail(row)}>
                  {expandedId === Number(row.id) ? '收起' : '详情'}
                </button>
                {meta.actions.map((action) => (
                  <button
                    key={action}
                    className="link"
                    type="button"
                    data-testid={`action-${row.id}-${action}`}
                    onClick={() => openAction(action, row)}
                  >
                    {action}
                  </button>
                ))}
              </td>
            </tr>
          ))}
          {!rows.length && (
            <tr>
              <td className="empty-state" colSpan={meta.fields.length + 2}>
                暂无{meta.name}数据，可先登记{meta.entity}
              </td>
            </tr>
          )}
        </tbody>
      </table></div>

      {expandedId !== null && (
        <section className="detail-panel" data-testid="detail-panel">
          <h3>{meta.entity}详情</h3>
          <ul className="detail-fields">
            {meta.detailFields.map((field) => (
              <li key={field}>
                <span>{field}</span>
                <strong>{String(rows.find((row) => Number(row.id) === expandedId)?.[field] ?? '—')}</strong>
              </li>
            ))}
          </ul>
          <h4>关联单据</h4>
          <ul className="related-list">
            {related.map((item) => (
              <li key={`${item.module}-${item.id}`}>
                {item.label}｜{item.status}｜{item.summary}
              </li>
            ))}
            {!related.length && <li>暂无关联单据</li>}
          </ul>
          <h4>操作回执</h4>
          <ul className="receipt-list">
            {receipts.map((item) => (
              <li key={item.key}>
                {item.action}｜{item.operator || '未留操作人'}｜{item.created_at}
              </li>
            ))}
            {!receipts.length && <li>暂无操作回执</li>}
          </ul>
          {detailError && <p className="error-text">{detailError}</p>}
        </section>
      )}

      {showCreate && (
        <div className="modal-backdrop" data-testid="create-modal">
          <form className="modal" onSubmit={(event) => void submitCreate(event)}>
            <h3>登记{meta.entity}</h3>
            {meta.fields.map((field) => (
              <label key={field} className="create-field">
                <span>{field}</span>
                <input
                  data-testid={`create-${field}`}
                  value={createValues[field] ?? ''}
                  onChange={(event) => setCreateValues({ ...createValues, [field]: event.target.value })}
                  required={meta.fields.slice(0, 3).includes(field)}
                />
              </label>
            ))}
            <div className="page-actions">
              <button className="btn" type="button" onClick={() => setShowCreate(false)}>取消</button>
              <button className="btn primary" data-testid="submit-create" type="submit" disabled={creating}>
                {creating ? '提交中…' : '确认登记'}
              </button>
            </div>
          </form>
        </div>
      )}

      {pendingAction && (
        <div className="modal-backdrop" data-testid="action-modal">
          <form className="modal" onSubmit={(event) => void submitAction(event)}>
            <h3>{pendingAction.action}</h3>
            <p className="modal-desc">
              {meta.entity} {String(pendingAction.row.id)}，当前状态「{pendingAction.row.status}」
            </p>
            <label className="create-field">
              <span>备注或原因</span>
              <input
                data-testid="action-remark"
                value={actionValues['备注'] ?? ''}
                onChange={(event) => setActionValues({ ...actionValues, 备注: event.target.value })}
              />
            </label>
            <label className="create-field">
              <span>补充字段</span>
              <input
                data-testid="action-extra"
                value={actionValues['补充'] ?? ''}
                onChange={(event) => setActionValues({ ...actionValues, 补充: event.target.value })}
              />
            </label>
            <div className="page-actions">
              <button className="btn" type="button" onClick={() => setPendingAction(null)}>取消</button>
              <button className="btn primary" data-testid="submit-action" type="submit" disabled={submitting}>
                {submitting ? '提交中…' : '确认提交'}
              </button>
            </div>
          </form>
        </div>
      )}

      <footer className="page-foot">
        <span>共 {total} 条{meta.name}记录</span>
        {errorMessage && <span className="error-text">{errorMessage}</span>}
      </footer>
    </section>
  )
}
