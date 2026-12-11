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

export const Boton = ({ children, onClick, disabled }: { children: ReactNode; onClick: () => void; disabled?: boolean }) => (
  <button type="button" onClick={onClick} disabled={disabled}
    className="cursor-pointer rounded-full border border-eje bg-superficie-1 px-[22px] py-2 text-sm text-texto transition-colors hover:border-serie focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-serie disabled:cursor-progress disabled:opacity-60">
    {children}
  </button>
);

/** Panel mientras llegan los datos: título y explicación (van en el HTML prerenderizado) y el hueco del gráfico */
export const PanelCargando = ({ titulo, nota, alto }: { titulo: ReactNode; nota: ReactNode; alto: number }) => (
  <Panel titulo={titulo} nota={nota}>
    <div className="animate-pulse rounded-lg bg-rejilla/40" style={{ height: alto }} aria-hidden="true" />
  </Panel>
);

/** Título pequeño de un gráfico dentro de un panel */
export const Subtitulo = ({ children }: { children: ReactNode }) => (
  <h3 className="mb-1.5 text-[13px] font-semibold text-texto-2">{children}</h3>
);
