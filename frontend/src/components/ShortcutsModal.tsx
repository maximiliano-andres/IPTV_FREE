import { useEffect, useRef } from "react";
import { Keyboard, X } from "lucide-react";

interface ShortcutsModalProps {
  open: boolean;
  onClose: () => void;
}

const SHORTCUTS = [
  { keys: "Espacio", desc: "Pausar o reanudar la reproducción" },
  { keys: "M", desc: "Silenciar / activar sonido" },
  { keys: "F", desc: "Pantalla completa" },
  { keys: "T", desc: "Activar o salir de Modo Cine" },
  { keys: "G", desc: "Abrir / cerrar Guía rápida de canales" },
  { keys: "[  /  ]", desc: "Canal anterior / siguiente (o RePág / AvPág)" },
  { keys: "?", desc: "Mostrar u ocultar esta ayuda" },
  { keys: "Esc", desc: "Cerrar guía rápida o ventana actual" },
];

export function ShortcutsModal({ open, onClose }: ShortcutsModalProps) {
  const closeBtnRef = useRef<HTMLButtonElement | null>(null);
  const previousFocusRef = useRef<HTMLElement | null>(null);

  useEffect(() => {
    if (open) {
      previousFocusRef.current = document.activeElement as HTMLElement | null;
      closeBtnRef.current?.focus();
    } else if (previousFocusRef.current) {
      previousFocusRef.current.focus();
      previousFocusRef.current = null;
    }
  }, [open]);

  if (!open) return null;

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div
        className="shortcuts-modal"
        role="dialog"
        aria-modal="true"
        aria-label="Atajos de teclado"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="modal-head">
          <div className="drawer-title">
            <Keyboard size={18} />
            <h3>Atajos de teclado</h3>
          </div>
          <button
            ref={closeBtnRef}
            type="button"
            className="btn-icon-sq"
            onClick={onClose}
            aria-label="Cerrar atajos"
          >
            <X size={16} />
          </button>
        </div>

        <ul className="shortcuts-list">
          {SHORTCUTS.map((item) => (
            <li key={item.keys} className="shortcut-row">
              <kbd className="shortcut-key">{item.keys}</kbd>
              <span className="shortcut-desc">{item.desc}</span>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}
