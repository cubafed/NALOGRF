import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { api, Transaction, YearResult } from "../api/client";

function TransactionTable({ txs }: { txs: Transaction[] }) {
  if (txs.length === 0) {
    return (
      <p>
        Операций пока нет. Загрузите CSV на вкладке «Загрузка». Для тестового файла
        sample_binance_2025.csv выберите биржу <strong>Binance</strong>.
      </p>
    );
  }
  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Дата</th>
            <th>Тип</th>
            <th>Актив</th>
            <th>Кол-во</th>
            <th>₽</th>
            <th>Источник</th>
          </tr>
        </thead>
        <tbody>
          {txs.map((t) => (
            <tr key={t.id}>
              <td>{new Date(t.ts).toLocaleString("ru-RU")}</td>
              <td>{t.type}</td>
              <td>{t.asset}</td>
              <td>{t.amount}</td>
              <td>{t.rub_value}</td>
              <td>{t.rate_source}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function ResultSummary({ result }: { result: YearResult }) {
  return (
    <div className="result-grid">
      <div className="stat">
        <span>Фин. результат</span>
        <strong>{result.financial_result_rub} ₽</strong>
      </div>
      <div className="stat">
        <span>Налоговая база</span>
        <strong>{result.tax_base_rub} ₽</strong>
      </div>
      <div className="stat highlight">
        <span>НДФЛ</span>
        <strong>{result.tax_rub} ₽</strong>
      </div>
      {result.warnings.length > 0 && (
        <ul className="warnings">
          {result.warnings.map((w, i) => (
            <li key={i}>{w}</li>
          ))}
        </ul>
      )}
    </div>
  );
}

export function ProjectDetail() {
  const { id } = useParams();
  const projectId = Number(id);
  const qc = useQueryClient();
  const [exchange, setExchange] = useState("binance");
  const [tab, setTab] = useState<"upload" | "preview" | "result">("upload");
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [replaceExisting, setReplaceExisting] = useState(true);

  const project = useQuery({
    queryKey: ["project", projectId],
    queryFn: () => api.getProject(projectId),
    enabled: Number.isFinite(projectId),
  });

  const txs = useQuery({
    queryKey: ["transactions", projectId],
    queryFn: () => api.listTransactions(projectId),
    enabled: Number.isFinite(projectId),
  });

  useEffect(() => {
    if (tab === "preview" && Number.isFinite(projectId)) {
      void txs.refetch();
    }
  }, [tab, projectId]);

  const result = useQuery({
    queryKey: ["result", projectId],
    queryFn: () => api.getResult(projectId),
    enabled: false,
    retry: false,
  });

  const importMut = useMutation({
    mutationFn: (file: File) => api.importCsv(projectId, exchange, file, replaceExisting),
    onSuccess: async (data) => {
      await qc.refetchQueries({ queryKey: ["transactions", projectId] });
      setTab("preview");
      if (data.imported === 0 && data.skipped_duplicates > 0) {
        return;
      }
    },
  });

  const calcMut = useMutation({
    mutationFn: () => api.calculate(projectId),
    onSuccess: (data) => {
      qc.setQueryData(["result", projectId], data);
      setTab("result");
    },
  });

  if (project.isLoading) return <p>Загрузка...</p>;
  if (project.error) return <p className="error">{(project.error as Error).message}</p>;

  return (
    <section>
      <h2>Проект {project.data?.year}</h2>
      {project.data && project.data.year !== 2024 && project.data.year !== 2025 && (
        <p className="error">
          Расчёт для {project.data.year} года недоступен. Создайте проект за 2024 или 2025.
        </p>
      )}
      <p className="muted">
        Порог прочих доходов: {project.data?.used_threshold_rub} ₽
      </p>

      <nav className="tabs">
        {(["upload", "preview", "result"] as const).map((t) => (
          <button
            key={t}
            type="button"
            className={tab === t ? "active" : ""}
            onClick={() => setTab(t)}
          >
            {t === "upload" ? "Загрузка" : t === "preview" ? "Операции" : "Результат"}
          </button>
        ))}
      </nav>

      {tab === "upload" && (
        <div className="panel">
          <p className="muted">
            Тестовый файл:{" "}
            <a href="/download/sample-binance-2025.csv" download>
              sample_binance_2025.csv
            </a>{" "}
            → биржа <strong>Binance</strong>
          </p>
          <label>
            Биржа
            <select value={exchange} onChange={(e) => setExchange(e.target.value)}>
              <option value="binance">Binance</option>
              <option value="bybit">Bybit</option>
              <option value="okx">OKX</option>
            </select>
          </label>
          <label className="file-label">
            CSV-файл
            <input
              type="file"
              accept=".csv,text/csv"
              onChange={(e) => setSelectedFile(e.target.files?.[0] ?? null)}
            />
          </label>
          <label className="checkbox">
            <input
              type="checkbox"
              checked={replaceExisting}
              onChange={(e) => setReplaceExisting(e.target.checked)}
            />
            Заменить существующие операции (перезагрузить CSV)
          </label>
          <button
            type="button"
            className="btn primary"
            disabled={!selectedFile || importMut.isPending}
            onClick={() => selectedFile && importMut.mutate(selectedFile)}
          >
            {importMut.isPending ? "Импорт..." : "Загрузить CSV"}
          </button>
          {importMut.data && (
            <p className="success">
              Распознано строк: {importMut.data.parsed_rows ?? "?"}, импортировано:{" "}
              {importMut.data.imported}, дублей: {importMut.data.skipped_duplicates}
            </p>
          )}
          {importMut.error && <p className="error">{(importMut.error as Error).message}</p>}
        </div>
      )}

      {tab === "preview" && (
        <div className="panel">
          {txs.isFetching && <p>Обновление списка...</p>}
          <TransactionTable txs={txs.data ?? []} />
          <button
            type="button"
            className="btn primary"
            onClick={() => calcMut.mutate()}
            disabled={calcMut.isPending || (txs.data?.length ?? 0) === 0}
          >
            Рассчитать НДФЛ
          </button>
          {calcMut.error && <p className="error">{(calcMut.error as Error).message}</p>}
        </div>
      )}

      {tab === "result" && (
        <div className="panel">
          {(calcMut.data || result.data) && (
            <ResultSummary result={(calcMut.data ?? result.data)!} />
          )}
          {!calcMut.data && !result.data && (
            <p>Сначала выполните расчёт на вкладке «Операции».</p>
          )}
          <button
            type="button"
            className="btn"
            onClick={() => calcMut.mutate()}
            disabled={calcMut.isPending}
          >
            Пересчитать
          </button>
        </div>
      )}

      <p className="disclaimer">
        Не является налоговой консультацией. Сверяйте с НК РФ и ФНС.
      </p>
    </section>
  );
}
