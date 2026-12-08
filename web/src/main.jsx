import { useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import './style.css';

const time = new Intl.DateTimeFormat(undefined, { timeStyle: 'medium' });

async function request(path, options) {
  const response = await fetch(`/api${path}`, options);
  const data = await response.json();
  if (!response.ok) throw new Error(data.error?.message || 'The lab API returned an error.');
  return data;
}

function State({ state }) {
  return <span className={`state ${state}`}>{state}</span>;
}

function Configuration({ station, bands, scenarios, disabled, onSave }) {
  const [config, setConfig] = useState(station.config);
  const changed = Object.keys(config).some(key => config[key] !== station.config[key]);
  return (
    <form className="configuration" onSubmit={event => { event.preventDefault(); onSave(config); }}>
      <fieldset disabled={disabled || station.state !== 'ready'}>
        <legend>Configuration</legend>
        <div className="fields">
          <label>Radio<select value={config.radio} onChange={event => {
            const radio = event.target.value;
            setConfig({ ...config, radio, band: bands[radio][0] });
          }}>
            {Object.keys(bands).map(radio => <option key={radio}>{radio}</option>)}
          </select></label>
          <label>Band<select value={config.band} onChange={event => setConfig({ ...config, band: event.target.value })}>
            {bands[config.radio].map(band => <option key={band}>{band}</option>)}
          </select></label>
          <label>Scenario<select value={config.scenario} onChange={event => setConfig({ ...config, scenario: event.target.value })}>
            {scenarios.map(scenario => <option key={scenario}>{scenario}</option>)}
          </select></label>
        </div>
        <button className="button secondary" type="submit" disabled={!changed}>Save configuration</button>
      </fieldset>
    </form>
  );
}

function App() {
  const [lab, setLab] = useState(null);
  const [selectedId, setSelectedId] = useState('lte-01');
  const [logs, setLogs] = useState(null);
  const [connection, setConnection] = useState('Connecting');
  const [actionError, setActionError] = useState('');
  const [pending, setPending] = useState('');
  const station = lab?.stations.find(item => item.id === selectedId);
  const lastSequence = station?.lastSequence;

  useEffect(() => {
    if (pending) return;
    const controller = new AbortController();
    let timeout;
    async function poll() {
      try {
        const result = await request('/stations', { signal: controller.signal });
        if (controller.signal.aborted) return;
        setLab(result);
        setConnection('API connected');
      } catch (error) {
        if (!controller.signal.aborted) setConnection('API unavailable');
      } finally {
        if (!controller.signal.aborted) timeout = setTimeout(poll, 2000);
      }
    }
    poll();
    return () => { controller.abort(); clearTimeout(timeout); };
  }, [pending]);

  useEffect(() => {
    if (!lastSequence) return;
    const controller = new AbortController();
    request(`/stations/${selectedId}/logs`, { signal: controller.signal })
      .then(({ events }) => setLogs({ id: selectedId, events }))
      .catch(error => { if (!controller.signal.aborted) setLogs({ id: selectedId, error: error.message }); });
    return () => controller.abort();
  }, [selectedId, lastSequence, connection]);

  async function mutate(label, config) {
    setPending(label);
    setActionError('');
    try {
      const base = `/stations/${selectedId}`;
      const options = config ? {
        method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(config),
      } : { method: 'POST' };
      const { station: updatedStation } = await request(config ? `${base}/configuration` : `${base}/actions/${label}`, options);
      setLab(previous => ({
        ...previous, stations: previous.stations.map(item => item.id === updatedStation.id ? updatedStation : item),
      }));
    } catch (error) {
      setActionError(error.message);
    } finally {
      setPending('');
    }
  }

  function select(id) {
    setSelectedId(id);
    setActionError('');
  }

  const visibleLogs = logs?.id === selectedId ? logs : null;
  const unavailable = connection !== 'API connected' || Boolean(pending);

  return (
    <main className="workspace">
      <header className="masthead">
        <div className="masthead-title"><span className="signal" aria-hidden="true"><i /><i /><i /><i /></span><h1>Wireless Test Lab</h1></div>
        <span className="connection"><span className={connection === 'API connected' ? 'connected' : ''} />{connection}</span>
      </header>
      <div className="introduction">
        <h2>Test stations</h2>
        <p>Configure and run simulated LTE and 5G NR stations.</p>
      </div>
      <div className="layout">
        <aside className="station-list" aria-label="Simulated stations">
          {lab ? lab.stations.map(item => (
            <button type="button" key={item.id} className={`station-card ${item.id === selectedId ? 'selected' : ''}`} aria-pressed={item.id === selectedId} disabled={Boolean(pending)} onClick={() => select(item.id)}>
              <span className="slot">{item.id}</span>
              <span className="station-title">{item.label}</span>
              <span className="station-meta"><span>{item.config.radio} / {item.config.band}</span><State state={item.state} /></span>
            </button>
          )) : <p className="placeholder">{connection === 'Connecting' ? 'Loading stations…' : 'Waiting for the lab API.'}</p>}
        </aside>
        {station && <div className="station-workspace">
          <section className="panel" aria-label="Station controls">
            <div className="panel-heading">
              <div><div className="slot">{station.id}</div><h3>{station.label}</h3></div>
              <State state={station.state} />
            </div>
            <Configuration key={`${station.id}:${JSON.stringify(station.config)}`} station={station} bands={lab.bands} scenarios={lab.scenarios} disabled={unavailable} onSave={config => mutate('configure', config)} />
            <div className="run-controls">
              <div><h4>Execution</h4><p>{station.run ? `Run ${station.run}` : 'No runs yet'}</p></div>
              <div className="buttons">
                {station.state === 'ready' && <button className="button primary" disabled={unavailable} onClick={() => mutate('start')}>Start run</button>}
                {station.state === 'running' && <>
                  <button className="button danger" disabled={unavailable} onClick={() => mutate('crash')}>Simulate fault</button>
                  <button className="button primary" disabled={unavailable} onClick={() => mutate('stop')}>Stop run</button>
                </>}
                {station.state === 'crashed' && <button className="button primary" disabled={unavailable} onClick={() => mutate('recover')}>Recover station</button>}
              </div>
            </div>
            {actionError && <p role="alert" className="error">{actionError}</p>}
          </section>
          <section className="panel log-panel">
            <div className="panel-heading"><h3>Station log</h3><span className="slot">{visibleLogs?.events?.length ?? 0} events</span></div>
            {visibleLogs?.error && <p role="alert" className="error">{visibleLogs.error}</p>}
            {!visibleLogs && <p className="placeholder">Loading station log…</p>}
            {visibleLogs?.events && <div className="table-wrap"><table>
              <thead><tr><th>Time</th><th>Level</th><th>Event</th><th>State</th></tr></thead>
              <tbody>{visibleLogs.events.map(event => <tr key={event.sequence}>
                <td><time dateTime={event.time}>{time.format(new Date(event.time))}</time></td>
                <td className={event.level === 'error' ? 'error-text' : 'muted'}>{event.level}</td>
                <td>{event.message}</td><td>{event.state}</td>
              </tr>)}</tbody>
            </table></div>}
          </section>
        </div>}
      </div>
    </main>
  );
}

createRoot(document.getElementById('root')).render(<App />);
