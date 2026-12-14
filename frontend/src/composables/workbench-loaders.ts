/** 工作台的列表加载与详情展开逻辑，从共享视图里拆出来，避免表现层继续膨胀。 */
import { useCallback, useRef, useState } from 'react'

import { listEntries, loadReceipts, loadRelated } from '@/api/backend-service'
import type { EntryRow, ModuleMeta, ReceiptRow, RelatedRow } from '@/data/types'

export type ListState = {
  rows: EntryRow[]
  total: number
  errorMessage: string
  reload: () => Promise<void>
  setErrorMessage: (message: string) => void
}

/** 按当前筛选条件重新读取列表；只接受最后一次请求的结果，避免乱序覆盖。 */
export function useWorkbenchList(meta: ModuleMeta, filters: Record<string, string>): ListState {
  const [rows, setRows] = useState<EntryRow[]>([])
  const [total, setTotal] = useState(0)
  const [errorMessage, setErrorMessage] = useState('')
  const requestNumber = useRef(0)
  const reload = useCallback(async () => {
    const current = ++requestNumber.current
    setErrorMessage('')
    try {
      const payload = await listEntries(meta.key, filters)
      if (current !== requestNumber.current) return
      setRows(payload.items)
      setTotal(payload.total)
    } catch (error) {
      if (current === requestNumber.current) {
        setErrorMessage(error instanceof Error ? error.message : '业务列表读取失败')
      }
    }
  }, [meta.key, filters])
  return { rows, total, errorMessage, reload, setErrorMessage }
}

export type DetailState = {
  related: RelatedRow[]
  receipts: ReceiptRow[]
  detailError: string
  expandedId: number | null
  toggleDetail: (row: EntryRow) => Promise<void>
}

/** 展开或收起某条记录的详情；收起时不再重新读取。 */
export function useWorkbenchDetail(meta: ModuleMeta): DetailState {
  const [related, setRelated] = useState<RelatedRow[]>([])
  const [receipts, setReceipts] = useState<ReceiptRow[]>([])
  const [detailError, setDetailError] = useState('')
  const [expandedId, setExpandedId] = useState<number | null>(null)
  const toggleDetail = useCallback(
    async (row: EntryRow) => {
      const id = Number(row.id)
      if (expandedId === id) {
        setExpandedId(null)
        return
      }
      setExpandedId(id)
      setDetailError('')
      try {
        setRelated(await loadRelated(meta.key, id))
        setReceipts(await loadReceipts(meta.key, id))
      } catch (error) {
        setDetailError(error instanceof Error ? error.message : '关联单据读取失败')
      }
    },
    [expandedId, meta.key],
  )
  return { related, receipts, detailError, expandedId, toggleDetail }
}
