import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { AlgorithmPanel } from './components/AlgorithmPanel.jsx';
import { AuthDialog } from './components/AuthDialog.jsx';
import { BackendNotice } from './components/BackendNotice.jsx';
import { BenchmarkPanel, benchmarkNotice } from './components/BenchmarkPanel.jsx';
import { CameraStage } from './components/CameraStage.jsx';
import { Collapsible } from './components/Collapsible.jsx';
import { FaceShapePanel } from './components/FaceShapePanel.jsx';
import { GlassesCatalog } from './components/GlassesCatalog.jsx';
import { PlacementPanel } from './components/PlacementPanel.jsx';
import { ReviewsPanel } from './components/ReviewsPanel.jsx';
import { SnapshotDialog } from './components/SnapshotDialog.jsx';
import { StabilityPanel } from './components/StabilityPanel.jsx';
import { StageHud } from './components/StageHud.jsx';
import { StageToolbar } from './components/StageToolbar.jsx';
import { StatusBar } from './components/StatusBar.jsx';
import { LayersPanel, ModelInfo, trackingStatus } from './components/TrackingPanel.jsx';
import { UserMenu } from './components/UserMenu.jsx';
import { DEFAULT_ALGO } from './core/algorithmLayers.js';
import { DEFAULT_FRAME_ID } from './core/frameStyles.js';
import { DEFAULT_PARAMS } from './core/oneEuroFilter.js';
import { PerfMonitor } from './core/perfMonitor.js';
import { useAuth } from './hooks/useAuth.js';
import { useBackend } from './hooks/useBackend.js';
import { useBenchmark } from './hooks/useBenchmark.js';
import { useCamera } from './hooks/useCamera.js';
import { useFaceLandmarker } from './hooks/useFaceLandmarker.js';
import { useFaceShapeState } from './hooks/useFaceShapeState.js';
import { useFaceTracking } from './hooks/useFaceTracking.js';
import { useMlFaceShape } from './hooks/useMlFaceShape.js';
import { useGlassesModel } from './hooks/useGlassesModel.js';
import { useGlassesScene } from './hooks/useGlassesScene.js';
import { useHashRoute } from './hooks/useHashRoute.js';
import { useModeComparison } from './hooks/useModeComparison.js';
import { useSnapshot } from './hooks/useSnapshot.js';
import { AdminPage } from './pages/AdminPage.jsx';
import { ProfilePage } from './pages/ProfilePage.jsx';
import { DEFAULT_STYLE } from './render/landmarkOverlay.js';
import { snapshotFileName } from './render/snapshot.js';

// Gözlük denerken yüz noktaları varsayılan olarak kapalı; teknik panelden açılabilir.
const INITIAL_OVERLAY = { ...DEFAULT_STYLE, showPoints: false, showContours: false, showBox: false };

/** Sahnenin üstünde gösterilecek uyarıyı seçer (yoksa null). */
function stageNotice(model, faceVisible) {
  if (model.status === 'loading') return { tone: 'info', title: 'Yüz modeli yükleniyor…' };
  if (model.status === 'error') return { tone: 'error', title: 'Model yüklenemedi', text: model.error };
  if (!faceVisible) {
    return {
      tone: 'warn',
      title: 'Yüz algılanamadı',
      text: 'Kameraya doğru bakın, yüzünüzün tamamen kadrajda ve iyi aydınlatılmış olduğundan emin olun.',
    };
  }
  return null;
}

export default function App() {
  const camera = useCamera();
  const model = useFaceLandmarker();
  const perf = useMemo(() => new PerfMonitor({ windowSize: 60 }), []);
  const overlayCanvasRef = useRef(null);
  const glassesCanvasRef = useRef(null);
  const threeCanvasRef = useRef(null);
  const labelCanvasRef = useRef(null);
  const [overlayStyle, setOverlayStyle] = useState(INITIAL_OVERLAY);
  const [view, setView] = useState({
    mode: '2d',
    showGlasses: true,
    showGeometry: false,
    showOccluders: false,
    stabilize: true,
    filterParams: { ...DEFAULT_PARAMS },
  });
  const [algo, setAlgo] = useState(DEFAULT_ALGO);
  // Yüz şekli analiz yöntemi (Aşama 14): geometrik (varsayılan) | SVM | karşılaştırma.
  const [analysisMethod, setAnalysisMethod] = useState('geometric');
  const [recSource, setRecSource] = useState('geometric');
  const mlEnabled = analysisMethod !== 'geometric';
  const scene3D = useGlassesScene(threeCanvasRef, view.mode === '3d');
  // Katalog, puanlar ve öneri kuralları backend'den bir kez yüklenir; kapalıysa yerel veriyle devam edilir.
  const backend = useBackend();
  const frameStyles = useMemo(() => backend.catalog.map((g) => g.style), [backend.catalog]);
  const [glassesId, setGlassesId] = useState(DEFAULT_FRAME_ID);

  // Hesap ve sayfalar (Aşama 11). Misafir her şeyi dener; giriş yalnızca puan/yorum, favori ve admin için.
  const auth = useAuth();
  const { page, navigate } = useHashRoute();
  const [authDialog, setAuthDialog] = useState({ open: false, mode: 'login' });
  const openAuth = useCallback((mode = 'login') => setAuthDialog({ open: true, mode }), []);
  const closeAuth = useCallback(() => setAuthDialog((d) => ({ ...d, open: false })), []);
  // Oturum kapanınca (çıkış, süre dolması, pasife alınma) ya da yetkisiz sayfada deneme ekranına dön.
  useEffect(() => {
    if (auth.status === 'loading') return;
    if ((page === 'profile' && !auth.user) || (page === 'admin' && !auth.isAdmin)) navigate('try');
  }, [auth.status, auth.user, auth.isAdmin, page, navigate]);
  const tryGlasses = useCallback(
    (slug) => {
      setGlassesId(slug);
      navigate('try');
    },
    [navigate],
  );
  const { model: glassesModel, glasses } = useGlassesModel(glassesId, backend.catalog);
  const { captureRef, capture } = useSnapshot();
  const running = camera.status === 'ready';
  const mode = view.mode === '3d' && scene3D.status !== 'error' ? '3d' : '2d';

  // Gerçek kamera ölçüm protokolü (Aşama 8): senaryo ayarlarını uygular, kareleri toplar.
  const bench = useBenchmark({
    perf,
    running,
    view,
    setView,
    algo,
    setAlgo,
    mode,
    env: () => ({
      resolution: camera.info ? `${camera.info.width}×${camera.info.height}` : null,
      frameRate: camera.info?.frameRate ?? null,
      delegate: model.delegate ?? null,
    }),
  });

  const { faceVisible, placementRef, stabilityRef, faceShapeRef, mlWindowRef } = useFaceTracking({
    videoRef: camera.videoRef,
    overlayCanvasRef,
    glassesCanvasRef,
    labelCanvasRef,
    sceneRef: scene3D.sceneRef,
    landmarkerRef: model.landmarkerRef,
    perf,
    enabled: running && model.status === 'ready',
    options: { overlay: overlayStyle, glasses, algorithm: algo, mlEnabled, ...view },
    captureRef,
    benchmarkRef: bench.recorderRef,
  });
  const ml = useMlFaceShape({ enabled: mlEnabled, faceShapeRef, mlWindowRef });
  // Öneriler seçilen yöntemin sonucuna göre. SVM kullanılamıyorsa geometrik sonuca düşülür (bu panelde belirtilir).
  const wantMlRecs = analysisMethod === 'ml' || (analysisMethod === 'compare' && recSource === 'ml');
  const recBasis = wantMlRecs && ml.status === 'ready' ? 'ml' : 'geometric';
  const faceShape = useFaceShapeState(faceShapeRef, {
    styles: frameStyles,
    rules: backend.rules,
    basis: recBasis,
    mlLabel: ml.result?.label ?? null, // son geçerli SVM sonucu (geometrikte olduğu gibi)
  });
  const comparison = useModeComparison(perf, running, algo.enabled);

  // Ekran görüntüsü: bir sonraki karede katmanlar birleştirilir, önizleme açılır.
  const [snapshot, setSnapshot] = useState(null);
  const [snapState, setSnapState] = useState({ busy: false, error: null });
  const takeSnapshot = useCallback(async () => {
    setSnapState({ busy: true, error: null });
    try {
      const shot = await capture({ showGlasses: view.showGlasses });
      setSnapshot({ ...shot, modelName: glassesModel.name, fileName: snapshotFileName(glassesModel.name) });
      setSnapState({ busy: false, error: null });
    } catch (err) {
      setSnapState({ busy: false, error: err.message });
    }
  }, [capture, view.showGlasses, glassesModel.name]);
  const closeSnapshot = useCallback(() => setSnapshot(null), []);

  const status = trackingStatus({ model, running, faceVisible });

  return (
    <div className="app">
      <header className="app-header">
        <div className="brand">
          <span className="brand-icon" aria-hidden>
            👓
          </span>
          <div>
            <h1>Sanal Gözlük Deneme</h1>
            <p>Gerçek zamanlı yüz takibi, yüz şekli analizi ve gözlük önerileri</p>
          </div>
        </div>
        <div className="header-actions">
          <div className={`status-pill status-pill--${status.tone}`} role="status">
            <span className="status-dot" />
            {status.text}
          </div>
          <UserMenu auth={auth} page={page} onNavigate={navigate} onOpenAuth={openAuth} />
          {running || camera.status === 'starting' ? (
            <button className="btn btn--ghost" onClick={camera.stop}>
              ⏹ Kamerayı durdur
            </button>
          ) : (
            <button className="btn" onClick={camera.start}>
              ▶ Kamerayı başlat
            </button>
          )}
        </div>
      </header>

      {page === 'profile' && (
        <main className="page">
          <ProfilePage auth={auth} onTry={tryGlasses} onRatingsChanged={backend.reload} />
        </main>
      )}
      {page === 'admin' && (
        <main className="page">
          <AdminPage auth={auth} onCatalogChanged={backend.reload} />
        </main>
      )}

      {/* Deneme ekranı başka sayfadayken yalnızca gizlenir: kamera ve yüz takibi kesilmez. */}
      <main className="layout" hidden={page !== 'try'}>
        <div className="layout-main">
          <CameraStage
            videoRef={camera.videoRef}
            status={camera.status}
            error={camera.error}
            errorName={camera.errorName}
            info={camera.info}
            onStart={camera.start}
            notice={benchmarkNotice(bench, faceVisible) ?? stageNotice(model, faceVisible)}
            hud={<StageHud perf={perf} mode={mode} />}
            toolbar={
              <StageToolbar
                mode={view.mode}
                onModeChange={(m) => setView((v) => ({ ...v, mode: m }))}
                showGlasses={view.showGlasses}
                onShowGlassesChange={(on) => setView((v) => ({ ...v, showGlasses: on }))}
                algorithm={algo.enabled}
                onAlgorithmChange={(on) => setAlgo((a) => ({ ...a, enabled: on }))}
                onSnapshot={takeSnapshot}
                canSnapshot={running}
                busy={snapState.busy}
                scene3D={scene3D}
              />
            }
            labels={<canvas ref={labelCanvasRef} className="stage-canvas stage-labels" />}
          >
            <canvas ref={glassesCanvasRef} className="stage-canvas" />
            <canvas ref={threeCanvasRef} className="stage-canvas" />
            <canvas ref={overlayCanvasRef} className="stage-canvas" />
          </CameraStage>
          {snapState.error && (
            <p className="error-text" role="alert">
              {snapState.error}
            </p>
          )}

          <BackendNotice status={backend.status} onRetry={backend.reload} />
          <GlassesCatalog
            recommendations={faceShape.recommendations}
            selectedId={glassesId}
            onSelect={setGlassesId}
            catalog={backend.catalog}
            ratings={backend.status === 'online' ? backend.ratings : {}}
            favorites={auth.user ? auth.favorites : undefined}
          />
          <ReviewsPanel
            glasses={glassesModel}
            backendStatus={backend.status}
            rating={backend.ratings[glassesModel.id]}
            onRated={backend.setRating}
            user={auth.user}
            isFavorite={auth.favorites.has(glassesModel.id)}
            onToggleFavorite={auth.toggleFavorite}
            onRequireLogin={openAuth}
            onAuthError={auth.handleAuthError}
          />
        </div>

        <aside className="layout-side">
          <AlgorithmPanel
            algo={algo}
            onAlgoChange={setAlgo}
            view={view}
            onViewChange={setView}
            mode={mode}
            perf={perf}
            comparison={comparison}
            placementRef={placementRef}
            stabilityRef={stabilityRef}
            faceShapeRef={faceShapeRef}
            ml={ml}
            mlWindowRef={mlWindowRef}
            analysisMethod={analysisMethod}
          />
          <FaceShapePanel
            view={faceShape}
            selectedId={glassesId}
            onSelect={setGlassesId}
            catalog={backend.catalog}
            method={analysisMethod}
            onMethodChange={setAnalysisMethod}
            ml={ml}
            recSource={recSource}
            onRecSourceChange={setRecSource}
            recFallback={wantMlRecs && recBasis === 'geometric'}
          />

          <section className="card card--tech" aria-labelledby="tech-title">
            <h2 id="tech-title">Teknik ayrıntılar</h2>
            <p className="muted small">Algoritmaları göstermek için açılır paneller.</p>
            <Collapsible title="Algoritma katmanları" hint="noktalar, geometri">
              <LayersPanel style={overlayStyle} onStyleChange={setOverlayStyle} view={view} onViewChange={setView} />
            </Collapsible>
            <Collapsible title="Stabilizasyon (One Euro)" hint={view.stabilize ? 'açık' : 'kapalı'}>
              <StabilityPanel placementRef={placementRef} stabilityRef={stabilityRef} view={view} onViewChange={setView} />
            </Collapsible>
            <Collapsible title="Yerleştirme hesapları" hint={mode.toUpperCase()}>
              <PlacementPanel placementRef={placementRef} mode={mode} />
            </Collapsible>
            <Collapsible
              title="Performans ölçümü"
              hint={bench.status === 'running' ? 'ölçülüyor…' : bench.results.length ? `${bench.results.length} senaryo` : 'protokol'}
            >
              <BenchmarkPanel bench={bench} running={running} />
            </Collapsible>
            <Collapsible title="Model bilgisi">
              <ModelInfo model={model} faceVisible={faceVisible} />
            </Collapsible>
          </section>
        </aside>
      </main>

      <StatusBar perf={perf} cameraInfo={camera.info} running={running} />
      <SnapshotDialog snapshot={snapshot} onClose={closeSnapshot} />
      <AuthDialog
        open={authDialog.open}
        initialMode={authDialog.mode}
        onClose={closeAuth}
        onLogin={auth.login}
        onRegister={auth.register}
      />
    </div>
  );
}
