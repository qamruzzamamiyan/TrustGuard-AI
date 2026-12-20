/**
 * SAMPLE DATA — FOR PROTOTYPE DISPLAY ONLY.
 *
 * These records are illustrative fixtures used when no backend is configured.
 * They are not AI results and every view that renders them shows a
 * "Sample data" label. Live decisions only ever come from the API service.
 */
import type { ActivityItem, CaseSummary, DecisionReport } from '@/lib/types'

export const SAMPLE_CASES: CaseSummary[] = [
  { id: 'TG-24081', customerName: 'Amara Okafor', requestType: 'Refund', status: 'APPROVE', date: '2026-12-19T09:12:00Z', reasonCode: 'POL-REF-30D' },
  { id: 'TG-24080', customerName: 'Lukas Brandt', requestType: 'Chargeback dispute', status: 'REJECT', date: '2026-12-19T08:41:00Z', reasonCode: 'TXN-MISMATCH' },
  { id: 'TG-24079', customerName: 'Priya Raman', requestType: 'Warranty claim', status: 'REQUEST_INFO', date: '2026-12-18T17:05:00Z', reasonCode: 'MISSING-PROOF' },
  { id: 'TG-24078', customerName: 'Diego Fernández', requestType: 'Goodwill credit', status: 'ESCALATE', date: '2026-12-18T15:22:00Z', reasonCode: 'EXC-CONFLICT' },
  { id: 'TG-24077', customerName: 'Hana Watanabe', requestType: 'Refund', status: 'APPROVE', date: '2026-12-18T11:48:00Z', reasonCode: 'POL-REF-30D' },
  { id: 'TG-24076', customerName: 'Oliver Grant', requestType: 'Subscription cancellation', status: 'APPROVE', date: '2026-12-18T10:03:00Z', reasonCode: 'POL-SUB-CANCEL' },
  { id: 'TG-24075', customerName: 'Fatima Zahra', requestType: 'Late delivery compensation', status: 'REJECT', date: '2026-12-17T16:30:00Z', reasonCode: 'TXN-DELIVERED-OT' },
  { id: 'TG-24074', customerName: 'Noah Kim', requestType: 'Price adjustment', status: 'REQUEST_INFO', date: '2026-12-17T13:14:00Z', reasonCode: 'MISSING-ORDER-ID' },
  { id: 'TG-24073', customerName: 'Elena Petrova', requestType: 'Refund', status: 'REJECT', date: '2026-12-17T09:56:00Z', reasonCode: 'POL-WINDOW-EXP' },
  { id: 'TG-24072', customerName: 'Marcus Bell', requestType: 'Account credit', status: 'ESCALATE', date: '2026-12-16T18:20:00Z', reasonCode: 'HIGH-VALUE' },
  { id: 'TG-24071', customerName: 'Sofia Rossi', requestType: 'Warranty claim', status: 'APPROVE', date: '2026-12-16T14:02:00Z', reasonCode: 'POL-WAR-12M' },
  { id: 'TG-24070', customerName: 'Kwame Mensah', requestType: 'Refund', status: 'PENDING', date: '2026-12-16T12:45:00Z' },
  { id: 'TG-24069', customerName: 'Isabelle Moreau', requestType: 'Exchange', status: 'APPROVE', date: '2026-12-15T15:31:00Z', reasonCode: 'POL-EXCH-60D' },
  { id: 'TG-24068', customerName: 'Arjun Mehta', requestType: 'Chargeback dispute', status: 'REJECT', date: '2026-12-15T10:17:00Z', reasonCode: 'TXN-MISMATCH' },
]

export const SAMPLE_ACTIVITY: ActivityItem[] = [
  { id: 'a1', caseId: 'TG-24081', kind: 'decided', message: 'Refund approved under 30-day return policy', at: '2026-12-19T09:12:00Z' },
  { id: 'a2', caseId: 'TG-24080', kind: 'decided', message: 'Chargeback claim contradicted by delivery record', at: '2026-12-19T08:41:00Z' },
  { id: 'a3', caseId: 'TG-24079', kind: 'info_requested', message: 'Proof of purchase requested from customer', at: '2026-12-18T17:05:00Z' },
  { id: 'a4', caseId: 'TG-24078', kind: 'escalated', message: 'Exception register conflict routed to senior reviewer', at: '2026-12-18T15:22:00Z' },
  { id: 'a5', caseId: 'TG-24070', kind: 'submitted', message: 'Case submitted with 3 source documents', at: '2026-12-16T12:45:00Z' },
]

const sample = (r: Omit<DecisionReport, 'source'>): DecisionReport => ({ ...r, source: 'sample' })

export const SAMPLE_REPORTS: Record<string, DecisionReport> = {
  'TG-24081': sample({
    caseId: 'TG-24081',
    customerName: 'Amara Okafor',
    requestType: 'Refund',
    customerMessage:
      'Hi, I bought the Aero wireless headphones on Dec 2 and they stopped charging. I would like a full refund to my card please.',
    decision: 'APPROVE',
    reasonCode: 'POL-REF-30D',
    explanation:
      'Purchase is within the 30-day refund window and the order was paid in full to the card on file. The defect claim is consistent with the product category policy, which does not require proof of defect for refunds inside the window.',
    confidence: 0.94,
    evidence: [
      { id: 'POL-4.2', sourceType: 'policy', label: 'Refund Policy §4.2 — 30-day window', excerpt: 'Electronics may be returned for a full refund within 30 days of delivery.' },
      { id: 'TXN-88213', sourceType: 'transaction', label: 'Order #88213', excerpt: 'Delivered 2026-12-04 · $149.00 · Visa •••• 4412' },
      { id: 'CLM-1', sourceType: 'customer_claim', label: 'Customer message', excerpt: 'Stopped charging' },
    ],
    missingFields: [],
    inconsistencies: [],
    verifiedFacts: [
      { statement: 'Order #88213 delivered on 4 Dec 2026 (15 days ago).', evidenceId: 'TXN-88213' },
      { statement: 'Paid $149.00 with Visa ending 4412.', evidenceId: 'TXN-88213' },
      { statement: 'Electronics are refundable within 30 days of delivery.', evidenceId: 'POL-4.2' },
    ],
    customerClaims: [
      { statement: 'Purchased on 2 Dec 2026.', status: 'verified', evidenceId: 'TXN-88213' },
      { statement: 'Headphones stopped charging.', status: 'unverified' },
    ],
    humanReview: { recommended: false },
    stages: [
      { key: 'policy', status: 'verified', summary: 'Matched Refund Policy §4.2.', evidenceIds: ['POL-4.2'] },
      { key: 'transaction', status: 'verified', summary: 'Order located and payment confirmed.', evidenceIds: ['TXN-88213'] },
      { key: 'claim', status: 'unverified', summary: 'Defect claim not verifiable, but not required by policy.', evidenceIds: ['CLM-1'] },
      { key: 'exception', status: 'verified', summary: 'No exceptions registered for this customer.', evidenceIds: [] },
    ],
    analyzedAt: '2026-12-19T09:12:00Z',
  }),
  'TG-24080': sample({
    caseId: 'TG-24080',
    customerName: 'Lukas Brandt',
    requestType: 'Chargeback dispute',
    customerMessage:
      'My package never arrived and nobody delivered anything to my address. I already told my bank. Refund the $612 now or I will escalate further.',
    decision: 'REJECT',
    reasonCode: 'TXN-MISMATCH',
    explanation:
      'The customer states the package never arrived, but the carrier record shows signed delivery at the billing address. The non-delivery claim is contradicted by a verified record, so the refund cannot be granted under the Delivery Disputes policy.',
    confidence: 0.91,
    evidence: [
      { id: 'POL-7.1', sourceType: 'policy', label: 'Delivery Disputes §7.1', excerpt: 'Refunds for non-delivery require no carrier proof of delivery.' },
      { id: 'TXN-87940', sourceType: 'transaction', label: 'Order #87940', excerpt: '$612.00 · Mastercard •••• 0931' },
      { id: 'TXN-87940-POD', sourceType: 'transaction', label: 'Carrier proof of delivery', excerpt: 'Delivered 2026-12-11 14:02 · Signed: L. BRANDT' },
      { id: 'CLM-1', sourceType: 'customer_claim', label: 'Customer message', excerpt: 'Package never arrived' },
    ],
    missingFields: [],
    inconsistencies: [
      {
        description: 'Delivery status conflicts with customer statement.',
        customerStatement: '“My package never arrived.”',
        recordStatement: 'Carrier POD: delivered 11 Dec 2026, 14:02, signed “L. BRANDT”.',
        evidenceId: 'TXN-87940-POD',
      },
    ],
    verifiedFacts: [
      { statement: 'Order #87940 total $612.00.', evidenceId: 'TXN-87940' },
      { statement: 'Signed delivery at billing address on 11 Dec 2026.', evidenceId: 'TXN-87940-POD' },
    ],
    customerClaims: [
      { statement: 'Package never arrived.', status: 'contradicted', evidenceId: 'TXN-87940-POD' },
      { statement: 'A bank dispute has been opened.', status: 'unverified' },
    ],
    humanReview: { recommended: false, reason: 'Monitor for formal chargeback notification from the issuer.' },
    stages: [
      { key: 'policy', status: 'verified', summary: 'Matched Delivery Disputes §7.1.', evidenceIds: ['POL-7.1'] },
      { key: 'transaction', status: 'verified', summary: 'Order and carrier POD located.', evidenceIds: ['TXN-87940', 'TXN-87940-POD'] },
      { key: 'claim', status: 'contradicted', summary: 'Non-delivery claim conflicts with POD.', evidenceIds: ['CLM-1'] },
      { key: 'exception', status: 'not_provided', summary: 'No exception register supplied.', evidenceIds: [] },
    ],
    analyzedAt: '2026-12-19T08:41:00Z',
  }),
  'TG-24079': sample({
    caseId: 'TG-24079',
    customerName: 'Priya Raman',
    requestType: 'Warranty claim',
    customerMessage:
      'My blender motor burned out after 8 months. I bought it at one of your stores but I lost the receipt. It should still be under warranty.',
    decision: 'REQUEST_INFO',
    reasonCode: 'MISSING-PROOF',
    explanation:
      'Warranty policy requires proof of purchase. No transaction record could be matched to the customer and no receipt was supplied, so eligibility cannot be determined yet.',
    confidence: 0.88,
    evidence: [
      { id: 'POL-9.3', sourceType: 'policy', label: 'Warranty Policy §9.3', excerpt: 'Claims require proof of purchase dated within 12 months.' },
      { id: 'CLM-1', sourceType: 'customer_claim', label: 'Customer message', excerpt: 'Bought in store, lost receipt' },
    ],
    missingFields: ['Proof of purchase (receipt or card statement)', 'Product serial number', 'Purchase store location'],
    inconsistencies: [],
    verifiedFacts: [
      { statement: 'Small appliances carry a 12-month warranty with proof of purchase.', evidenceId: 'POL-9.3' },
    ],
    customerClaims: [
      { statement: 'Purchased in-store roughly 8 months ago.', status: 'unverified' },
      { statement: 'Motor burned out.', status: 'unverified' },
    ],
    humanReview: { recommended: false },
    stages: [
      { key: 'policy', status: 'verified', summary: 'Matched Warranty Policy §9.3.', evidenceIds: ['POL-9.3'] },
      { key: 'transaction', status: 'unverified', summary: 'No matching transaction found for this customer.', evidenceIds: [] },
      { key: 'claim', status: 'unverified', summary: 'Purchase date and defect cannot be confirmed.', evidenceIds: ['CLM-1'] },
      { key: 'exception', status: 'not_provided', summary: 'No exception register supplied.', evidenceIds: [] },
    ],
    analyzedAt: '2026-12-18T17:05:00Z',
  }),
  'TG-24078': sample({
    caseId: 'TG-24078',
    customerName: 'Diego Fernández',
    requestType: 'Goodwill credit',
    customerMessage:
      'Your manager Sarah promised me a $200 credit last month for the installation problems. I still have not received it.',
    decision: 'ESCALATE',
    reasonCode: 'EXC-CONFLICT',
    explanation:
      'An exception exists for this customer, but it authorises $75 rather than the $200 claimed, and the approving manager differs from the one named. The amount exceeds agent authority, so a human reviewer must confirm.',
    confidence: 0.72,
    evidence: [
      { id: 'POL-12.1', sourceType: 'policy', label: 'Goodwill Credits §12.1', excerpt: 'Credits above $100 require supervisor approval.' },
      { id: 'EXC-0417', sourceType: 'exception', label: 'Exception #0417', excerpt: 'Goodwill credit $75 · Approved by M. Chen · 2026-11-14' },
      { id: 'TXN-86102', sourceType: 'transaction', label: 'Installation order #86102', excerpt: 'Service visit rescheduled twice' },
      { id: 'CLM-1', sourceType: 'customer_claim', label: 'Customer message', excerpt: 'Promised $200 by Sarah' },
    ],
    missingFields: [],
    inconsistencies: [
      {
        description: 'Credit amount and approver differ from the exception register.',
        customerStatement: '“Sarah promised me a $200 credit.”',
        recordStatement: 'Exception #0417: $75 approved by M. Chen on 14 Nov 2026.',
        evidenceId: 'EXC-0417',
      },
    ],
    verifiedFacts: [
      { statement: 'Installation for order #86102 was rescheduled twice.', evidenceId: 'TXN-86102' },
      { statement: 'A $75 goodwill exception is on file.', evidenceId: 'EXC-0417' },
    ],
    customerClaims: [
      { statement: 'A $200 credit was promised.', status: 'contradicted', evidenceId: 'EXC-0417' },
      { statement: 'Promise made by a manager named Sarah.', status: 'unverified' },
      { statement: 'Installation had problems.', status: 'verified', evidenceId: 'TXN-86102' },
    ],
    humanReview: {
      recommended: true,
      reason: 'Claimed amount exceeds agent authority and conflicts with the registered exception. Supervisor should confirm whether a separate verbal commitment was made.',
    },
    stages: [
      { key: 'policy', status: 'verified', summary: 'Matched Goodwill Credits §12.1.', evidenceIds: ['POL-12.1'] },
      { key: 'transaction', status: 'verified', summary: 'Installation order located.', evidenceIds: ['TXN-86102'] },
      { key: 'claim', status: 'contradicted', summary: 'Claimed amount conflicts with register.', evidenceIds: ['CLM-1'] },
      { key: 'exception', status: 'contradicted', summary: 'Exception #0417 found with different terms.', evidenceIds: ['EXC-0417'] },
    ],
    analyzedAt: '2026-12-18T15:22:00Z',
  }),
}
