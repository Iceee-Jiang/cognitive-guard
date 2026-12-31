import type { Level } from './gate'

export const LV: Record<Level, { text: string; bg: string; grad: string; soft: string; border: string; ring: string }> = {
  L0: { text: 'text-l0', bg: 'bg-l0', grad: 'grad-aqua', soft: 'bg-l0/10', border: 'border-l0', ring: 'ring-l0/30' },
  L1: { text: 'text-l1', bg: 'bg-l1', grad: 'grad-blue', soft: 'bg-l1/10', border: 'border-l1', ring: 'ring-l1/30' },
  L2: { text: 'text-l2', bg: 'bg-l2', grad: 'grad-violet', soft: 'bg-l2/10', border: 'border-l2', ring: 'ring-l2/30' },
  L3: { text: 'text-l3', bg: 'bg-l3', grad: 'grad-sunset', soft: 'bg-l3/10', border: 'border-l3', ring: 'ring-l3/30' },
}

export const VALUE_LABELS: Record<string, string> = {
  student: '学生',
  non_student: '非学生',
  unknown: '未知',
  explicit: '明确',
  inferred: '推断',
  implicit: '隐含',
  absent: '无',
  none: '无',
  learning: '学习',
  verification: '核对自己的答案',
  debugging: '排错',
  creation: '写作生成',
  solving: '解决问题',
  information: '信息查询',
  assessment: '评估中',
  other: '其他',
  partial: '部分掌握',
  confused: '仍有困惑',
  mastered: '已掌握',
  solid: '已掌握',
}
