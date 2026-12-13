import { useState, type ReactNode } from "react";

interface Props {
  titulo: ReactNode;
  id?: string;
  /** Nota bajo el título */
  nota?: ReactNode;
  /** Acción a la derecha del título (además de «Ver tabla») */
  accion?: ReactNode;
  /** Si se da, aparece «Ver tabla» y, al pulsarlo, esta tabla bajo el gráfico */
  tabla?: () => ReactNode;
  children: ReactNode;
}

/** Tarjeta de la portada: título, nota, contenido y, opcionalmente, su tabla de datos */
export function Panel({ titulo, id, nota, accion, tabla, children }: Props) {
  const [verTabla, setVerTabla] = useState(false);
  return (
    <section id={id} className="mb-4 rounded-xl bg-superficie-1 px-5 py-[18px]">
      <div className="mb-1 flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1">
        <h2 className="text-[17px] font-bold">{titulo}</h2>
        <div className="flex gap-4">
          {accion}
          {tabla && <BotonEnlace onClick={() => setVerTabla((v) => !v)}>{verTabla ? "Ocultar tabla" : "Ver tabla"}</BotonEnlace>}
        </div>
      </div>
      {nota && <Nota>{nota}</Nota>}
      {children}
      {tabla && verTabla && <div className="desliza mt-2 max-h-80 overflow-auto">{tabla()}</div>}
    </section>
  );
}

export const Nota = ({ children, className = "" }: { children: ReactNode; className?: string }) => (
  <p className={`mb-3 text-[13px] text-texto-2 ${className}`}>{children}</p>
);

/** Aviso destacado con una barra a la izquierda (histórico o clasificación en curso) */
export const Aviso = ({ children }: { children: ReactNode }) => (
  <p className="mb-3 border-l-[3px] border-serie pl-2.5 text-[13px] text-texto-2">{children}</p>
);

export const BotonEnlace = ({ children, onClick }: { children: ReactNode; onClick: () => void }) => (
  <button type="button" onClick={onClick}
    className="cursor-pointer text-[13px] text-texto-2 underline decoration-eje underline-offset-2 hover:text-texto hover:decoration-current">
    {children}
  </button>
);

/** Botón redondo. Desactivado = cargando (es lo único para lo que se desactiva): lleva el indicador */
export const Boton = ({ children, onClick, disabled }: { children: ReactNode; onClick: () => void; disabled?: boolean }) => (
  <button type="button" onClick={onClick} disabled={disabled} aria-busy={disabled}
    className="inline-flex cursor-pointer items-center gap-2 rounded-full border border-eje bg-superficie-1 px-[22px] py-2 text-sm text-texto transition-colors hover:border-serie focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-serie disabled:cursor-progress disabled:opacity-70">
    {disabled && <Spinner tam={16} />}
    {children}
  </button>
);

/** Indicador de carga giratorio. Con «reducir movimiento» activado no gira (queda el texto) */
export const Spinner = ({ tam = 28 }: { tam?: number }) => (
  <svg viewBox="0 0 24 24" width={tam} height={tam} className="motion-safe:animate-spin text-texto-2" fill="none" aria-hidden="true">
    <circle cx="12" cy="12" r="9.5" stroke="currentColor" strokeOpacity=".2" strokeWidth="2.5" />
    <path d="M21.5 12A9.5 9.5 0 0 0 12 2.5" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" />
  </svg>
);

/** Hueco de un gráfico, tabla o cifra que aún no ha llegado: el indicador y «Cargando…» */
export const CajaCargando = ({ alto, texto = "Cargando…", className = "" }: { alto: number; texto?: string; className?: string }) => (
  <div role="status" aria-live="polite" style={{ height: alto }}
    className={`flex flex-col items-center justify-center gap-2.5 rounded-lg bg-rejilla/25 text-[13px] text-texto-2 ${className}`}>
    <Spinner />
    <span>{texto}</span>
  </div>
);

/** Envuelve un gráfico que ya se ve pero se está recargando (otro filtro): lo atenúa y pone el indicador encima */
export const Recargando = ({ activo, children }: { activo: boolean; children: ReactNode }) => (
  <div className="relative" aria-busy={activo}>
    {children}
    {activo && (
      <div role="status" className="absolute inset-0 z-[2] flex justify-center rounded-xl bg-superficie-1/60 [container-type:size]">
        {/* Al 40 % del alto del panel (cqh: unidades del contenedor) y, en los largos, como mucho a 280 px */}
        <div className="mt-[min(40cqh,280px)] flex h-fit items-center gap-2 rounded-full border border-rejilla bg-superficie-1 px-4 py-2 text-[13px] text-texto shadow-[0_2px_12px_rgba(0,0,0,.18)]">
          <Spinner tam={18} /> Actualizando…
        </div>
      </div>
    )}
  </div>
);

/** Panel mientras llegan los datos: título y explicación (van en el HTML prerenderizado) y el hueco del gráfico */
export const PanelCargando = ({ titulo, nota, alto }: { titulo: ReactNode; nota: ReactNode; alto: number }) => (
  <Panel titulo={titulo} nota={nota}>
    <CajaCargando alto={alto} />
  </Panel>
);

/** Título pequeño de un gráfico dentro de un panel */
export const Subtitulo = ({ children }: { children: ReactNode }) => (
  <h3 className="mb-1.5 text-[13px] font-semibold text-texto-2">{children}</h3>
);
