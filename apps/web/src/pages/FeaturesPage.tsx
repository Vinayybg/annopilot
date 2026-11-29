import { Link } from "react-router-dom";

type Feature = { name: string; text: string; where: string; keys?: string[] };
type Group = { title: string; lead: string; color: string; items: Feature[] };

const FLOW: [string, string, string][] = [
  ["Upload", "your images,", "#4363d8"],
  ["Suggest", "model proposes", "#46f0f0"],
  ["Review", "you accept or fix", "#f0b34a"],
  ["Audit", "measure the errors", "#b04fd6"],
  ["Export", "COCO, YOLO, VOC", "#86d07a"],
];
const FLOW_SUB = ["duplicates removed", "boxes per label", "keyboard or mouse", "95% interval", "with certificate"];

const GROUPS: Group[] = [
  {
    title: "Label faster",
    lead: "The model proposes, you decide.",
    color: "#46f0f0",
    items: [
      { name: "Suggestions for any label", text: "Type your own label names. An open-vocabulary detector (OWLv2) uses them as prompts, so new kinds of images work without training.", where: "Editor, Suggest boxes" },
      { name: "Trained specialist", text: "A fine-tuned RF-DETR model for litter is more accurate on the classes it knows. Auto mode uses it only when it knows every label in the project.", where: "Editor, model menu" },
      { name: "Click to box", text: "Click an object and Segment Anything, running locally, returns a tight box. You still choose the label.", where: "Editor, Click to box", keys: ["B"] },
      { name: "Undo and redo", text: "Every box you draw, move, relabel, accept, reject or delete can be undone and redone, up to 100 steps per image.", where: "Editor, top bar", keys: ["Ctrl+Z", "Ctrl+Y"] },
      { name: "Find and filter images", text: "Search the project's images by file name, or show only the ones that still have suggestions waiting. A badge on each image shows how many.", where: "Project page, Images" },
      { name: "Display controls", text: "Raise brightness or contrast to see faint objects and change how filled the boxes look, without touching the saved image. Press ? for every shortcut.", where: "Editor, left side", keys: ["?"] },
      { name: "Accept confident suggestions", text: "One click accepts every suggestion scoring 70% or more, and a single Undo brings them all back.", where: "Editor, top bar" },
      { name: "Filmstrip", text: "All images in the project run along the bottom of the editor. Click one to jump to it; the current image is highlighted.", where: "Editor, bottom" },
      { name: "Keyboard review", text: "Accept a suggestion, reject it, set the class and move between images without touching the mouse.", where: "Editor", keys: ["Enter", "Delete", "1-9", "A", "D", "N"] },
    ],
  },
  {
    title: "Trust the labels",
    lead: "Know how often the model is wrong before you train on it.",
    color: "#f0b34a",
    items: [
      { name: "Auto-label with error control", text: "Pick a target error rate. Confident boxes are accepted automatically, medium ones go to a review queue, the rest are left to you.", where: "Project page, Auto-label" },
      { name: "Audit", text: "Check a random sample of the auto-accepted boxes. The app reports the observed error with a 95% interval and compares it with your target.", where: "Project page, Audit" },
      { name: "Dataset check", text: "Finds labels with few boxes, lopsided labels, tiny boxes, doubled boxes and images with no boxes. Each finding links to the image.", where: "Project page, Dataset check" },
      { name: "Effort meter", text: "Logs every action and estimates the time saved against drawing every box by hand, and says which numbers are measured and which are assumed.", where: "Project page, Effort" },
    ],
  },
  {
    title: "Your data, your models",
    lead: "Everything runs on your machine.",
    color: "#86d07a",
    items: [
      { name: "Runs locally", text: "All models run in Docker on a laptop CPU. No image leaves the machine and no hosted AI API is used.", where: "Whole app" },
      { name: "COCO, YOLO and Pascal VOC export", text: "Each export includes the images in a zip. COCO also carries a quality certificate with counts per label and the audit result.", where: "Project page, Export" },
      { name: "Duplicates and rotation", text: "Duplicate uploads are detected and photo rotation stored in the file is applied, so boxes line up with what you see.", where: "Project page, Images" },
      { name: "From labels to a trained model", text: "A step-by-step guide and a script turn an export into a training set for your own detector.", where: "docs/labels-to-model.md" },
    ],
  },
];

export default function FeaturesPage() {
  return (
    <div className="page features">
      <div className="page-head">
        <div>
          <h2>Features</h2>
          <p>What AnnoPilot does, grouped by what you are trying to get done, and where to find each part.</p>
        </div>
        <Link to="/projects" className="btn">
          Open workspace
        </Link>
      </div>

      <section className="how" aria-label="How a session flows">
        <svg viewBox="0 0 1000 150" role="img" aria-label="Upload, suggest, review, audit, export">
          {[0, 1, 2, 3].map((i) => (
            <path key={i} d={`M ${i * 200 + 150} 75 L ${i * 200 + 230} 75`} className="flow-line-svg" stroke={FLOW[i][2]} />
          ))}
          {FLOW.map(([t, d, c], i) => (
            <g key={t} transform={`translate(${i * 200 + 10} 20)`}>
              <rect width="140" height="110" rx="10" fill="#161b20" stroke={c} strokeWidth="2" />
              <rect width="140" height="6" rx="3" fill={c} />
              <text x="70" y="48" textAnchor="middle" fill={c} fontSize="19" fontWeight="600">{t}</text>
              <text x="70" y="74" textAnchor="middle" fill="#8b949b" fontSize="12">{d}</text>
              <text x="70" y="92" textAnchor="middle" fill="#8b949b" fontSize="12">{FLOW_SUB[i]}</text>
            </g>
          ))}
        </svg>
      </section>

      {GROUPS.map((g) => (
        <section key={g.title} className="fgroup" style={{ ["--c" as string]: g.color }}>
          <header>
            <h3>{g.title}</h3>
            <p>{g.lead}</p>
          </header>
          <ul>
            {g.items.map((f) => (
              <li key={f.name}>
                <h4>{f.name}</h4>
                <p>{f.text}</p>
                <small>
                  {f.where}
                  {f.keys && (
                    <span className="keys">
                      {f.keys.map((k) => (
                        <kbd key={k}>{k}</kbd>
                      ))}
                    </span>
                  )}
                </small>
              </li>
            ))}
          </ul>
        </section>
      ))}
    </div>
  );
}
