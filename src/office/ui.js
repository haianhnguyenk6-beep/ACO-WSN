(function () {
    'use strict';
    function $(id) { return document.getElementById(id); }
    var vi = document.body.getAttribute('data-lang') === 'VI';
    function t(a, b) { return vi ? a : b; }
    function put(id, value) { $(id).textContent = String(value); }
    function clear(node) { while (node.firstChild) { node.removeChild(node.firstChild); } }
    function show(id, visible) {
        $(id).style.display = visible ? '' : 'none';
        if (visible) { $(id).removeAttribute('hidden'); }
        else { $(id).setAttribute('hidden', 'hidden'); }
    }
    function finite(n) { return typeof n === 'number' && isFinite(n); }
    function integer(n) { return finite(n) && Math.floor(n) === n; }
    function fallback(n, value) { return n === null || typeof n === 'undefined' ? value : n; }
    function has(list, n) { return list.indexOf(n) !== -1; }
    var names = ['Reactive ACO', 'Causal Reserve Joint ACO', 'Causal Efficiency ACO'];
    var short = ['Reactive', 'Reserve', 'Efficiency'];
    var colors = ['#1d4ed8', '#00796f', '#b45309'];
    var keys = ['reactive_aco', 'reserve_joint_aco', 'efficiency_aco'];
    var arms = ['v69', 'v105', 'v113'];
    var intelControls = ['seeds', 'pdr', 'radius', 'rounds', 'voltage'];
    var ids = ['run', 'dataset', 'mode', 'seed', 'greedy', 'hc'].concat(intelControls);
    var state = null, busy = false;
    var labels = {
        title: t('ACO–WSN • DEMO TRỰC TIẾP', 'ACO–WSN • LIVE DEMO'),
        ld: t('Bộ dữ liệu', 'Dataset'), la: t('Xem chi tiết ACO', 'Inspect ACO'),
        run: t('CHẠY MÔ PHỎNG', 'RUN SIMULATION'), export: t('XUẤT CSV', 'EXPORT CSV'),
        mapTitle: t('Hình học mạng', 'Network geometry'), compare: t('So sánh ba ACO', 'Three ACO strategies'),
        cov: t('Phủ %', 'Cov. %'), del: t('Gói nhận', 'Packets'),
        footer: t('HAUI • NHÓM 12 | Lượt chạy khám phá, không phải benchmark khóa.', 'HAUI • GROUP 12 | Exploratory live run, not locked benchmark.'),
        advancedLabel: t('Cấu hình Intel', 'Intel settings'), lSeeds: t('Số seed', 'Seed count'),
        lPdr: t('Ngưỡng PDR', 'PDR threshold'), lRadius: t('Bán kính cảm nhận (m)', 'Sensing radius (m)'),
        lRounds: t('Số vòng', 'Rounds'), traceLabel: t('Chi tiết từng vòng và tối ưu', 'Round trace and optimization log'),
        routeRoundLabel: t('Vòng định tuyến', 'Routing round'), lm: t('Chế độ', 'Mode'), lv: t('Điện áp', 'Voltage'),
        retryHealth: t('Kiểm tra kết nối', 'Retry connection')
    };
    Object.keys(labels).forEach(function (k) { put(k, labels[k]); });
    document.documentElement.lang = vi ? 'vi' : 'en';
    $('voltage').options[0].text = t('Tự động', 'Auto');
    $('voltage').options[1].text = t('Lịch sử (không điện áp)', 'Historical (no voltage)');
    $('voltage').options[2].text = t('Bắt buộc điện áp đo', 'Measured voltage required');
    $('mode').options[0].text = t('Chạy tùy chỉnh', 'Custom run');
    $('mode').options[1].text = t('Tái lập benchmark', 'Benchmark replay');
    var ua = navigator.userAgent || '';
    var engine = document.documentMode ? 'Trident / IE mode ' + document.documentMode :
        /Edge\//.test(ua) ? 'EdgeHTML' : /Edg\//.test(ua) ? 'Edge-based' :
        /Chrome\//.test(ua) ? 'Chromium-based' : 'Unknown browser engine';
    put('runtime', engine + ' | ES5 / XHR');
    $('runtime').title = ua;
    if (document.documentMode || !('open' in document.createElement('details'))) {
        document.body.className += ' legacy-layout';
        $('advanced').setAttribute('open', 'open');
        $('traceDetails').setAttribute('open', 'open');
    }
    function api(path, timeout, done) {
        var xhr, completed = false;
        function finish(err, data) {
            if (completed) { return; }
            completed = true;
            done(err, data);
        }
        try {
            xhr = new XMLHttpRequest();
            xhr.open('GET', path, true);
            xhr.timeout = timeout;
            xhr.onload = function () {
                var data;
                try { data = JSON.parse(xhr.responseText); }
                catch (e) { finish(new Error('HTTP ' + xhr.status + ': invalid JSON')); return; }
                if (xhr.status < 200 || xhr.status >= 300) {
                    finish(new Error('HTTP ' + xhr.status + ': ' + (data.error || 'Request failed')));
                } else { finish(null, data); }
            };
            xhr.onerror = function () { finish(new Error('Network/TLS error (XHR status ' + xhr.status + ')')); };
            xhr.ontimeout = function () { finish(new Error('Request timed out: ' + path.split('?')[0])); };
            xhr.onabort = function () { finish(new Error('Request cancelled')); };
            xhr.send(null);
        } catch (e) { finish(e); }
    }
    function health() {
        put('health', t('Đang kiểm tra HTTPS/API…', 'Checking backend/API…'));
        $('retryHealth').disabled = true;
        api('/api/health', 10000, function (err, data) {
            $('retryHealth').disabled = false;
            if (err) { put('health', t('Mất kết nối: ', 'Disconnected: ') + err.message); return; }
            put('health', data.synthetic_ready ? t('Backend sẵn sàng', 'Backend ready') : t('Intel sẵn sàng • thiếu NumPy', 'Intel ready • NumPy missing'));
        });
    }
    function isIntel() { return $('dataset').value.indexOf('intel') === 0; }
    function isReplay() { return $('mode').value === 'replay'; }
    function defaultSeed() { return $('dataset').value === 'syn7' ? 61000 : 44053; }
    function reset() {
        state = null;
        show('routeControls', false);
        show('csvFallback', false);
        $('routeRound').value = 1;
        ['rows', 'energybars', 'map', 'trace'].forEach(function (id) { clear($(id)); });
        ['detail', 'moves', 'legend', 'note'].forEach(function (id) { put(id, ''); });
        $('export').disabled = true;
        put('status', t('Bấm chạy để tính kết quả mới.', 'Run to compute new results.'));
    }
    function lockControls() {
        $('seed').disabled = isReplay();
        show('advanced', isIntel());
        intelControls.forEach(function (id) { $(id).disabled = !isIntel() || isReplay(); });
    }
    function config() {
        $('seed').value = defaultSeed();
        if (isReplay() && isIntel()) {
            $('voltage').value = 'measured';
            $('seeds').value = 4; $('pdr').value = 0.12; $('radius').value = 4; $('rounds').value = 24;
        }
        lockControls();
        reset();
    }
    function svgElement(tag, attrs, parent) {
        var node = document.createElementNS('http://www.w3.org/2000/svg', tag);
        Object.keys(attrs).forEach(function (k) { node.setAttribute(k, attrs[k]); });
        parent.appendChild(node);
        return node;
    }
    function drawTrace(run, intel) {
        var container = $('trace'), table = document.createElement('table'), thead = document.createElement('thead'), body = document.createElement('tbody'), head = document.createElement('tr');
        thead.appendChild(head); table.appendChild(thead); table.appendChild(body);
        clear(container);
        [t('Vòng','Round'), t('Phủ kết nối %','Connected coverage %'), t('Gói nhận','Delivered'), t('Năng lượng mJ','Energy mJ')].forEach(function (name) {
            var th = document.createElement('th'); th.textContent = name; head.appendChild(th);
        });
        (run.trace || []).forEach(function (row) {
            var tr = body.insertRow(-1);
            [row.round, 100 * row.connected_coverage, row.delivered, intel ? row.energy_mj_model : row.energy_mj].forEach(function (value) {
                tr.insertCell(-1).textContent = finite(value) ? String(Number(value.toFixed(5))) : '—';
            });
        });
        container.appendChild(table);
        put('moves', JSON.stringify(intel ? {sources: run.sources, relay_awake: run.relay_awake, greedy_applied: run.greedy_applied, hill_climbing: run.hill_climbing} :
            {greedy_log: run.greedy_log || [], hc_log: run.hc_log || []}, null, 2));
    }
    function draw() {
        if (!state) { return; }
        var i = Number($('algo').value), s = state, r = s.detail[i], svg = $('map');
        var xs = s.nodes.map(function (n) { return n.x; }), ys = s.nodes.map(function (n) { return n.y; });
        var xmin = Math.min.apply(null, xs), xmax = Math.max.apply(null, xs), ymin = Math.min.apply(null, ys), ymax = Math.max.apply(null, ys);
        var scale = Math.min(360 / (xmax - xmin || 1), 174 / (ymax - ymin || 1)), cx = (xmin + xmax) / 2, cy = (ymin + ymax) / 2;
        var positions = {};
        s.nodes.forEach(function (n) { positions[n.id] = [200 + (n.x - cx) * scale, 105 + (n.y - cy) * scale]; });
        var snapshot = s.routes && s.routes[i] && s.routes[i][Number($('routeRound').value) - 1];
        var active = s.intel ? r.sources : (snapshot ? snapshot.awake : []), connected = snapshot ? snapshot.connected : [],
            alive = snapshot ? snapshot.alive : [], relays = r.relay_awake || [];
        var route = s.intel ? r.parent_routes : (snapshot ? snapshot.parents : null);
        var edges = route ? Object.keys(route).map(function (n) { return [Number(n), Number(route[n])]; }) : s.edges;
        clear(svg);
        show('routeControls', !!snapshot);
        put('routeRoundValue', snapshot ? snapshot.round : 1);
        edges.forEach(function (edge) {
            var a = edge[0], b = edge[1], p = positions[a], q = positions[b], usable = s.intel ? has(relays,a) : has(connected,a);
            if (!p || !q) { return; }
            svgElement('line', {x1:p[0], y1:p[1], x2:q[0], y2:q[1], stroke:usable?colors[i]:'#a8b8ca', 'stroke-width':usable?1.7:0.65,
                'stroke-dasharray':snapshot&&!usable?'3 3':'none', opacity:usable?1:0.7, 'data-parent':a+':'+b}, svg);
        });
        s.nodes.forEach(function (node) {
            var id = Number(node.id), p = positions[id];
            var dead = snapshot && !has(alive,id);
            var role = id === 0 ? 'sink' : dead ? 'dead' : has(active,id) ? 'source' : ((s.intel && has(relays,id)) || (snapshot && has(connected,id))) ? 'relay' : 'other';
            var fill = role === 'dead' ? '#dc2626' : role === 'source' ? colors[i] : role === 'relay' ? '#789cba' : '#b1c1d1';
            var n = svgElement(id === 0 ? 'rect' : 'circle', id === 0 ?
                {x:p[0]-5,y:p[1]-5,width:10,height:10,rx:2,fill:'#183150','data-node':id,'data-role':role} :
                {cx:p[0],cy:p[1],r:3.6,fill:fill,'data-node':id,'data-role':role},svg);
            svgElement('title',{},n).textContent = id === 0 ? 'Sink' : String(id) + ' • ' + role;
        });
        put('mapTitle', route ? t('Cây định tuyến thực tế','Actual routing tree') : t('Hình học mạng','Network geometry'));
        put('legend', s.intel ? t('Màu ACO: nguồn • xanh xám: relay đang dùng • xám: nút khác. Sink minh họa.','ACO color: source • blue-gray: used relay • gray: other mote. Schematic sink.') :
            snapshot ? t('Màu ACO: nguồn còn sống • xanh xám: nút kết nối không cảm nhận • đỏ: hết pin/hỏng • nét đứt: đường không còn kết nối cuối vòng.','ACO color: live sensing source • blue-gray: connected non-sensing node • red: dead/failed • dashed: route no longer connected at round end.') :
            t('Cạnh vô tuyến khả thi; không phải cây định tuyến thực tế.','Feasible radio edges, not the actual routing tree.'));
        put('detail', names[i] + ' • ' + (s.intel ? t('Nguồn','Sources') + ': ' + r.sources.length + ' • ' + t('Bước HC','HC moves') + ': ' +
            ((r.hill_climbing && r.hill_climbing.moves) || []).length + ' • ' + t('Kiến đánh giá','Ant evaluations') + ': ' + r.ants_evaluated :
            t('Lượt bỏ nguồn','Greedy removals') + ': ' + fallback(r.greedy_removed,0) + ' • ' + t('Đổi parent','HC moves') + ': ' + fallback(r.hc_moves,0)));
        put('del', s.intel ? t('Nhu cầu %','Demand %') : t('Gói nhận','Packets'));
        put('cov', s.intel ? t('Phủ kết nối %','Connected cov. %') : t('Phủ kết nối sau sự kiện %','Post-event connected cov. %'));
        clear($('rows')); clear($('energybars'));
        var max = Math.max(1, Math.max.apply(null, s.metrics.map(function (m) { return m.energy; })));
        drawTrace(r, s.intel);
        s.metrics.forEach(function (m,j) {
            var tr = document.createElement('tr');
            if (j === i) { tr.className = 'selected'; }
            [short[j], m.coverage.toFixed(2), s.intel ? m.delivery.toFixed(2) : m.packets, m.energy.toFixed(2)].forEach(function (v) {
                var td = document.createElement('td'); td.textContent = v; tr.appendChild(td);
            });
            $('rows').appendChild(tr);
            var row = document.createElement('div'), nm = document.createElement('span'), track = document.createElement('div'), bar = document.createElement('div'), value = document.createElement('span');
            row.className='barrow'; nm.textContent=short[j]; track.className='track'; bar.className='bar';
            bar.style.width=(100*m.energy/max)+'%'; bar.style.background=colors[j]; track.appendChild(bar); value.textContent=m.energy.toFixed(2)+' mJ';
            row.appendChild(nm); row.appendChild(track); row.appendChild(value); $('energybars').appendChild(row);
        });
        put('note', (s.replay ? t('Đã đối chiếu số liệu slide. ','Verified against slide values. ') : '') +
            (s.intel ? s.nseed + t(' seed; ',' seed(s); ') + s.rounds + t(' vòng; điện áp: ',' rounds; voltage: ') + s.voltage +
                t('; độ phủ và giao gói trung bình; bản đồ seed đầu.','; mean coverage and delivery; map of first seed.') :
                t('44 vòng; aggregate_matched / surge / single_relay. Cây tại cuối vòng đã chọn.','44 rounds; aggregate_matched / surge / single_relay. Tree at selected round end.')));
    }
    function safeDraw() { try { draw(); } catch (e) { put('status', t('Lỗi hiển thị: ','Display error: ') + e.message); } }
    function run() {
        if (busy) { return; }
        var dataset = $('dataset').value, intel = isIntel(), replay = isReplay(), seed = replay ? defaultSeed() : Number($('seed').value);
        var nseed = intel ? (replay ? 4 : Number($('seeds').value)) : 1, pdr = replay ? 0.12 : Number($('pdr').value),
            radius = replay ? 4 : Number($('radius').value), rounds = intel ? (replay ? 24 : Number($('rounds').value)) : 44;
        var count = dataset === 'intel54' ? 54 : 48, side = dataset === 'syn5' ? 5 : 7, g = Number($('greedy').checked), h = Number($('hc').checked);
        if (!integer(seed) || seed < 0 || seed > 999999 - nseed + 1 || $('seed').value === '' ||
            (intel && (!integer(nseed) || nseed < 1 || nseed > 8 || !integer(rounds) || rounds < 4 || rounds > 48 || !finite(pdr) || pdr < 0.01 || pdr > 0.8 || !finite(radius) || radius < 2 || radius > 9))) {
            put('status', t('Seed hoặc cấu hình Intel không hợp lệ.','Invalid seed or Intel settings.')); return;
        }
        reset(); busy = true; ids.forEach(function (id) { $(id).disabled = true; });
        put('status', t('Đang chạy mã Python gốc…','Running original Python engine…'));
        var query = replay ? '/addin/replay?dataset='+dataset+'&greedy='+g+'&hc='+h+(intel?'':'&routing_trace=1') :
            intel ? '/api/intel/experiment?seed='+seed+'&seeds='+nseed+'&count='+count+'&pdr='+pdr+'&radius='+radius+'&rounds='+rounds+'&voltage_mode='+encodeURIComponent($('voltage').value)+'&greedy='+g+'&hc='+h :
            '/api/v113/simulate?seed='+seed+'&side='+side+'&regime=aggregate_matched&traffic=surge&fault=single_relay&greedy='+g+'&hc='+h+'&routing_trace=1';
        api(query, 120000, function (err,d) {
            try {
                if (err) { throw err; }
                var detail, metrics, nodes, edges = [], routes = null;
                if (intel) {
                    var z = d.trials[0];
                    detail = keys.map(function (k) { return z.algorithms[k]; });
                    nodes = z.nodes.concat([z.sink_display]);
                    metrics = keys.map(function (k) {
                        var a = d.trials.map(function (x) { return x.algorithms[k].summary; });
                        function mean(field) { return a.reduce(function (sum,r) { return sum + Number(r[field]); },0)/a.length; }
                        return {coverage:100*mean('mean_connected_coverage'),packets:mean('delivered_packets'),delivery:100*mean('mean_delivery_over_potential'),energy:mean('total_energy_mj_model')};
                    });
                } else {
                    detail = arms.map(function (k) { return d.runs[k]; }); nodes = d.geometry.nodes; edges = d.geometry.edges;
                    metrics = detail.map(function (r) { return {coverage:100*r.mean_post_connected_coverage,packets:r.delivered,delivery:null,energy:r.energy_mj}; });
                    routes = arms.map(function (k) { return d.routing_trace && d.routing_trace[k]; });
                    if (routes.some(function (rows) { return !Array.isArray(rows) || rows.length !== rounds; })) { throw Error('Missing routing snapshots'); }
                }
                if (metrics.some(function (m) { return !finite(m.coverage)||!finite(m.energy)||!finite(m.packets)||(intel&&!finite(m.delivery)); })) { throw Error('Invalid API metrics'); }
                if (replay && !(d.replay && d.replay.verified)) { throw Error('Replay not verified'); }
                state = {intel:intel,seed:seed,g:g,h:h,detail:detail,metrics:metrics,nodes:nodes,edges:edges,routes:routes,dataset:dataset,nseed:nseed,pdr:pdr,radius:radius,rounds:rounds,replay:replay,proof:d.replay,
                    voltage:intel?d.trials[0].dataset.voltage_mode:'not_applicable'};
                $('routeRound').max=rounds; draw(); $('export').disabled=false;
                put('status', t('Hoàn tất: kết quả chạy mới từ Python.','Completed: newly computed Python results.') +
                    (replay?t(' Khớp 9 chỉ số slide.',' 9 slide metrics matched.')+(intel?' '+seed+'–'+(seed+nseed-1):''):''));
            } catch (e) { state=null; put('status',t('Lỗi: ','Error: ')+e.message); }
            finally { busy=false; ids.forEach(function (id) { $(id).disabled=false; }); lockControls(); }
        });
    }
    function exportCsv() {
        if (!state) { return; }
        var s = state, proof = s.proof || {}, lines = ['dataset,seed_start,seed_count,algorithm,greedy,hc,mean_connected_coverage_pct,post_event_connected_coverage_pct,mean_packets_received,demand_delivery_pct,energy_mj,rounds,pdr_threshold,sensing_radius_m,verified_replay,voltage_mode,reference_sha256'];
        s.metrics.forEach(function (m,i) { lines.push([s.dataset,s.seed,s.nseed,names[i],s.g,s.h,s.intel?m.coverage:'',s.intel?'':m.coverage,m.packets,fallback(m.delivery,''),m.energy,s.rounds,s.intel?s.pdr:'',s.intel?s.radius:'',fallback(proof.verified,false),s.voltage,fallback(proof.reference_sha256,'')].join(',')); });
        var csv = lines.join('\r\n'), file = 'ACO_live_results.csv';
        $('csvText').value = csv;
        show('csvFallback', true);
        put('csvHelp', t('Nếu không lưu được CSV trong PowerPoint, sao chép nội dung bên dưới.','If PowerPoint blocks the CSV download, copy the content below.'));
        try {
            var blob = new Blob([csv],{type:'text/csv;charset=utf-8'});
            if (navigator.msSaveOrOpenBlob) { navigator.msSaveOrOpenBlob(blob,file); return; }
            var URLFactory = window.URL || window.webkitURL, a = document.createElement('a');
            if (!URLFactory || !('download' in a)) { return; }
            var url = URLFactory.createObjectURL(blob);
            a.href=url; a.download=file; document.body.appendChild(a); a.click(); document.body.removeChild(a);
            setTimeout(function () { URLFactory.revokeObjectURL(url); },1000);
        } catch (e) { put('csvHelp',t('Tải CSV bị chặn; sao chép nội dung bên dưới. ','Download blocked; copy the content below. ')+e.message); }
    }
    $('dataset').onchange=config; $('mode').onchange=config;
    ['seed','greedy','hc'].concat(intelControls).forEach(function (id) { $(id).onchange=reset; });
    $('algo').onchange=safeDraw; $('routeRound').oninput=safeDraw; $('routeRound').onchange=safeDraw;
    $('run').onclick=run; $('export').onclick=exportCsv; $('retryHealth').onclick=health;
    config();
    $('run').disabled = false;
    window.acoUiStarted = true;
    health();
}());
