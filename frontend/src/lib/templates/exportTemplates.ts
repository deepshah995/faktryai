export interface TemplateDefinition {
  id: string;
  name: string;
  record_type: string;
  description: string;
  filename: string;
  headers: string[];
  rows: (string | number)[][];
}

export const TEMPLATES: Record<string, TemplateDefinition> = {
  service_ticket: {
    id: "service_ticket",
    name: "Ingredient & Production Run PO Template",
    record_type: "service_ticket",
    description:
      "Tracks bakery production runs, ingredient POs, contracted rate, and planned quantities.",
    filename: "food_mfg_production_runs_po_template",
    headers: [
      "ticket_number",
      "customer_name",
      "service_date",
      "quantity",
      "unit",
      "rate",
      "amount",
      "notes",
    ],
    rows: [
      [
        "PO-4401",
        "Prairie Gold Flour Mills",
        "2026-11-12",
        2000,
        "lbs",
        0.42,
        840.0,
        "High-Gluten Bread Flour — Sourdough Batch A (Lot SD-1042)",
      ],
      [
        "PO-4410",
        "Maple Ridge Dairy",
        "2026-11-14",
        600,
        "lbs",
        3.2,
        1920.0,
        "Unsalted Cultured Butter — Croissant Lamination Lot",
      ],
      [
        "PO-4415",
        "Golden Yolk Eggs",
        "2026-11-16",
        450,
        "lbs",
        2.1,
        945.0,
        "Pasteurized Liquid Whole Eggs — Brioche Run B",
      ],
    ],
  },
  invoice: {
    id: "invoice",
    name: "Supplier & Customer Invoice Template",
    record_type: "invoice",
    description:
      "ERP billing & AP invoices audited by CostSentry for 3-way PO rate creep and duplicate billing.",
    filename: "food_mfg_invoices_template",
    headers: [
      "invoice_number",
      "customer_name",
      "invoice_date",
      "quantity",
      "unit",
      "rate",
      "amount",
      "related_ticket",
    ],
    rows: [
      [
        "INV-9021",
        "Prairie Gold Flour Mills",
        "2026-11-12",
        2000,
        "lbs",
        0.54,
        1080.0,
        "PO-4401",
      ],
      [
        "INV-9024",
        "Maple Ridge Dairy",
        "2026-11-14",
        600,
        "lbs",
        3.2,
        1920.0,
        "PO-4410",
      ],
      [
        "INV-9028",
        "Golden Yolk Eggs",
        "2026-11-17",
        450,
        "lbs",
        2.1,
        945.0,
        "PO-4415",
      ],
    ],
  },
  load_record: {
    id: "load_record",
    name: "Receiving Scale & Dock Inspection Template",
    record_type: "load_record",
    description:
      "Certified receiving dock floor-scale slips compared by RecipeGuard against PO and recipe standard weights.",
    filename: "food_mfg_receiving_scale_slips_template",
    headers: [
      "scale_ticket_no",
      "customer_name",
      "scale_date",
      "quantity",
      "unit",
      "rate",
      "total_amount",
      "ingredient_type",
    ],
    rows: [
      [
        "RCV-110",
        "Maple Ridge Dairy",
        "2026-11-14",
        540,
        "lbs",
        3.2,
        1728.0,
        "Unsalted Cultured Butter (60 lbs short-shipped)",
      ],
      [
        "RCV-114",
        "Prairie Gold Flour Mills",
        "2026-11-12",
        2000,
        "lbs",
        0.42,
        840.0,
        "High-Gluten Bread Flour (50 lb Bags)",
      ],
      [
        "RCV-118",
        "Golden Yolk Eggs",
        "2026-11-18",
        500,
        "kg",
        3.85,
        1925.0,
        "Pasteurized Liquid Eggs, Cane Sugar & Chocolate Chips",
      ],
    ],
  },
  dispatch_record: {
    id: "dispatch_record",
    name: "Production Schedule & Oven Line Template",
    record_type: "dispatch_record",
    description:
      "Bakery & packaging shift assignments checked by LinePulse to detect unlogged oven line changeovers.",
    filename: "food_mfg_production_schedule_template",
    headers: [
      "dispatch_id",
      "customer_name",
      "scheduled_date",
      "units",
      "unit_type",
      "unit_rate",
      "estimated_value",
      "line_status",
    ],
    rows: [
      [
        "SCH-771",
        "Prairie Gold Flour Mills",
        "2026-11-16",
        1.0,
        "run",
        0.0,
        0.0,
        "Completed Oven Line B Run (ERP Showed Cancelled)",
      ],
      [
        "SCH-774",
        "Maple Ridge Dairy",
        "2026-11-12",
        1.0,
        "run",
        150.0,
        150.0,
        "Completed — Croissant & Butter Lamination Packaging",
      ],
      [
        "SCH-779",
        "Golden Yolk Eggs",
        "2026-11-16",
        1.0,
        "run",
        225.0,
        225.0,
        "Completed — Brioche & Active Dry Yeast Line",
      ],
    ],
  },
};

function sanitizeCsvCell(val: string | number): string {
  let raw = String(val ?? "");
  if (/^[=+\-@\t\r]/.test(raw)) {
    raw = `'${raw}`;
  }
  return `"${raw.replace(/"/g, '""')}"`;
}

export function downloadTemplate(
  templateId: string,
  format: "csv" | "excel" = "csv",
): void {
  const template = TEMPLATES[templateId] || TEMPLATES.service_ticket;
  const rows = [template.headers, ...template.rows];
  const csvContent = rows
    .map((row) => row.map((cell) => sanitizeCsvCell(cell)).join(","))
    .join("\n");

  const bom = format === "excel" ? "\uFEFF" : "";
  const mime =
    format === "excel" ? "text/csv;charset=utf-8;" : "text/csv;charset=utf-8;";
  const ext = "csv";
  const blob = new Blob([bom + csvContent], { type: mime });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `${template.filename}.${ext}`;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(url);
}

export const REQUIRED_TEMPLATE_COLUMNS = [
  {
    field: "external_reference",
    label: "Production Run / PO / Invoice #",
    required: true,
    aliases: "ticket_number, po_number, invoice_number, rcv_id, reference",
    description: "Unique PO, production run, receiving slip, or invoice number",
  },
  {
    field: "customer_reference",
    label: "Supplier / Customer Name",
    required: true,
    aliases: "supplier_name, customer_name, vendor, account",
    description: "Supplier or customer account name",
  },
  {
    field: "service_date",
    label: "Transaction Date",
    required: true,
    aliases: "service_date, receive_date, invoice_date, scheduled_date",
    description: "Transaction date (YYYY-MM-DD)",
  },
  {
    field: "quantity",
    label: "Quantity / Weight",
    required: false,
    aliases: "quantity, qty, weight, units",
    description: "Measured count, weight (lbs/kg), or oven line run hours",
  },
  {
    field: "rate",
    label: "Unit Rate ($)",
    required: false,
    aliases: "rate, unit_price, unit_rate",
    description: "Contracted unit price in USD",
  },
  {
    field: "amount",
    label: "Total Amount ($)",
    required: true,
    aliases: "amount, total, invoice_amount",
    description: "Total line or invoice amount in USD",
  },
];
