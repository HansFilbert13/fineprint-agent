// What the chat says while the agent works on an answer. It follows the words of the user, because nobody
// knows yet what the agent will choose. So it never says that something is being changed: that needs a click on Approve.

const has = (...words: string[]) => new RegExp(`(?<![a-z])(?:${words.join('|')})`, 'i')

const CHANGE = has('change', 'switch', 'use ', 'make', 'create', 'set ', 'try ', 'ganti', 'ubah', 'pakai', 'buat', '改', '换', '換', '做')

/** Things to do in the app. The first that fits counts. To add one: all of its patterns must be in the message. */
const ACTIONS: { needs: RegExp[]; text: string }[] = [
  { needs: [has('undo', 'go back', 'back to', 'revert', 'batalkan', 'kembalikan', '撤销', '撤銷')], text: 'Looking at what was changed before…' },
  { needs: [has('rename', 'ganti nama', '改名', '重命名')], text: 'Preparing a new name for you to approve…' },
  { needs: [CHANGE, has('design', 'desain', 'template', 'look', '设计', '設計')], text: 'Looking through the designs…' },
  {
    needs: [has('finding', 'claim', 'skeptic', 'researcher', 'agents?(?![a-z])', 'why did you', 'did you', 'not checked', 'not confirmed', 'temuan', '发现', '發現')],
    text: 'Looking at how the review was done…',
  },
  { needs: [has('remove', 'delete', 'hapus', '删除', '刪除')], text: 'Checking what can be removed…' },
  { needs: [has('find', 'search', 'look for', 'get ', 'add ', 'download', 'cari', 'tambah', '找', '搜'), has('annual report', 'laporan tahunan', '年报', '年報')], text: 'Checking how to get the annual report…' },
  { needs: [has('check again', 'review again', 'run again', 'start (?:the |a |this )?(?:review|check)', 'periksa lagi', '重新')], text: 'Checking if a review can start…' },
  { needs: [CHANGE, has('memo', 'slides?', 'presentation', 'presentasi', 'powerpoint')], text: 'Looking at the memo and slides…' },
  { needs: [has('should (?:we|i|the bank)', 'approve the loan', 'reject the loan', 'worth lending', 'pinjamkan')], text: 'Looking at what the review found…' },
  { needs: [has('what can you', 'how do i', 'how does (?:this|the) (?:app|agent|chat)', 'help(?![a-z])', 'what next', 'what now', 'bisa apa', 'bantu')], text: 'Looking at what you can do here…' },
]

/** Subjects of a question. Its second part goes into "Looking for … in the documents". */
const SUBJECTS: [RegExp, string][] = [
  [has('borrowing', 'debt', 'utang', 'hutang', '借款'), 'the borrowings'],
  [has('loan', 'pinjaman', '贷款', '貸款'), 'the loan details'],
  [has('pledge', 'collateral', 'charge over', 'jaminan', '抵押'), 'pledged assets'],
  [has('revenue', 'sales', 'turnover', 'pendapatan', 'penjualan', '收入'), 'the revenue'],
  [has('profit', 'loss', 'margin', 'earnings', 'laba', 'rugi', '利润', '利潤', '亏损', '虧損'), 'the profit figures'],
  [has('cash', 'kas(?![a-z])', '现金', '現金'), 'the cash figures'],
  [has('customer', 'client', 'pelanggan', '客户', '客戶'), 'the customers'],
  [has('director', 'chairman', 'management', 'ceo', 'direktur', '董事'), 'the people who run the company'],
  [has('auditor', 'audit', '核数', '核數', '审计', '審計'), "the auditor's report"],
  [has('related part', 'shareholder', 'pemegang saham', '股东', '股東'), 'related parties and shareholders'],
  [has('ratio', 'gearing', 'rasio', '比率'), 'the figures behind the ratios'],
]

/** Without a clear subject it stays general, because a wrong text is worse than a plain one. */
export function waitingFor(message: string): string {
  const action = ACTIONS.find(({ needs }) => needs.every((words) => words.test(message)))
  if (action) return action.text
  const subject = SUBJECTS.find(([words]) => words.test(message))
  return subject ? `Looking for ${subject[1]} in the documents…` : 'Thinking about your message…'
}
