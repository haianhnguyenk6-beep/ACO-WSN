"""Read-only explanations of historical frozen validation decisions.

The synthetic validation history and the Intel Lab comparison use separate
protocols. No policy is run here.
"""
from __future__ import annotations
import json
from pathlib import Path
BASE = Path(__file__).resolve().parent
HISTORY = (('v105', 'Causal Reserve Joint ACO', 'Bộ lọc dự trữ và QoS.', 'v105'), ('v110', 'Thử nghiệm lưu trữ', 'Thử nghiệm bổ sung tìm kiếm tuyến cục bộ, không phải thuật toán trong demo chính.', 'v110'), ('v113', 'Causal Efficiency ACO', 'Cải tiến cách chọn tuyến và đưa cảm biến vào chế độ chờ.', 'v110'))
GATES = {'real_joint_route_updates': ('Thay đổi tuyến thực', 'Ít nhất 3 lần đổi parent-route được chấp nhận, không tính ứng viên bị loại.'), 'observed_feedback_wakes': ('Đánh thức theo phản hồi', 'Đủ số lần đánh thức quan sát được.'), 'early_reactivation': ('Khôi phục sớm', 'Đánh thức kịp thời khi chất lượng dịch vụ suy giảm.'), 'nontrivial_activation': ('Tắt/mở có ý nghĩa', 'Có hoạt động nghỉ sensor trên đủ số mạng.'), 'paired_delivery': ('Gói nhận ghép cặp', 'Không suy giảm quá ngưỡng trên các mạng có lỗi.'), 'paired_joint_service': ('Dịch vụ + phủ ghép cặp', 'Duy trì đồng thời QoS và coverage trên các mạng có lỗi.'), 'paired_connected_coverage': ('Coverage ghép cặp', 'Không suy giảm coverage quá ngưỡng ở các cặp mạng.'), 'coverage_each_cell': ('Coverage mỗi nhóm', 'Bảo toàn coverage theo từng tổ hợp kịch bản.'), 'mean_connected_coverage': ('Coverage trung bình', 'Không giảm quá giới hạn coverage cho phép.'), 'mean_delivered': ('Gói nhận trung bình', 'Số gói nhận trung bình sau lỗi không thấp hơn đối chứng.'), 'joint_service': ('Vòng joint service', 'Số vòng đồng thời đạt QoS và coverage không giảm.'), 'mean_service75': ('Vòng dịch vụ ≥75%', 'Số vòng đạt ngưỡng dịch vụ 75% không giảm.'), 'energy_per_packet': ('Năng lượng trên mỗi gói', 'Chi phí mJ/gói không vượt đối chứng.'), 'total_energy': ('Tổng năng lượng', 'Tổng năng lượng sau lỗi không vượt đối chứng.'), 'offered_suppression': ('Gói nguồn bị giữ lại', 'Tỷ lệ gói bị giữ lại không vượt ngưỡng công bố.')}
FIXES = {'real_joint_route_updates': {'observation': 'Bộ điều kiện nhận tuyến hiện tại chưa cho đủ thay đổi tuyến thực, dù có thể sinh ra tuyến ứng viên.', 'possible_cause': 'Giả thuyết kỹ thuật: bộ lọc stress/độ phủ/dự trữ relay quá chặt, hoặc tuyến mới không cải thiện đủ năng lượng. Cần đọc log từ chối để phân biệt.', 'proposal': 'Ghi lý do từ chối mỗi candidate; dùng tìm kiếm parent cục bộ có pheromone và kiểm tra cây về Sink, năng lượng, QoS trước khi nhận. Không nới ngưỡng validation sau khi xem kết quả.', 'verify': 'Chạy validation mới trên seed độc lập; yêu cầu số lần đổi tuyến thật ≥3 và kiểm lại các gate coverage, gói nhận, năng lượng.'}, 'mean_delivered': {'observation': 'Số gói nhận trung bình sau lỗi thấp hơn đối chứng trong nhóm mạng có lỗi.', 'possible_cause': 'Các lần standby/giữ nguồn có thể gây mất cơ hội gửi gói; dữ liệu tổng hợp không tự chứng minh đó là nguyên nhân duy nhất.', 'proposal': 'Thêm cơ chế reactivation theo QoS quan sát, bảo vệ relay còn kết nối và theo dõi số gói nhận trên nhu cầu tiềm ẩn.', 'verify': 'Đối chứng ghép cặp cùng seed/tải/lịch lỗi; hiệu gói nhận trung bình phải ≥0, đồng thời kiểm soát coverage.'}, 'total_energy': {'observation': 'Năng lượng mô hình sau lỗi vượt mức trung bình của đối chứng, dù năng lượng trên gói có thể không tăng.', 'possible_cause': 'Cơ chế bật lại sensor và truyền bổ sung có thể lấn át lợi ích tiết kiệm; muốn kết luận phải phân rã chi phí TX/RX/sensing và Sink.', 'proposal': 'Tối ưu năng lượng theo toàn bộ vòng và vòng đời sensor; so sánh cả tổng mJ lẫn mJ/gói và đảm bảo chất lượng dịch vụ không giảm.', 'verify': 'Kiểm tra tỷ số tổng năng lượng ≤1 với ngưỡng khóa, không đánh đổi bằng cách làm giảm nhu cầu gói ở mẫu số.'}}

def _json(p):
    return json.loads(p.read_text(encoding='utf-8'))

def get_diagnostics():
    from app import check_seal_light
    check_seal_light()
    records = []
    for key, name, subtitle, prefix in HISTORY:
        root = BASE / ('outputs_' + key)
        selection = _json(root / 'selection.json')
        protocol = _json(root / 'protocol.json')
        validation = _json(root / 'validation.json')
        checks = selection['checks']
        if len(checks) != 15 or set(checks) != set(GATES):
            raise ValueError('Historical 15-gate schema has changed: ' + key)
        faults = validation['fault_summary']
        delivery_key = 'avg_' + prefix + '_post_delivered'
        energy_key = 'avg_' + prefix + '_post_energy_mj'
        base_delivery = faults['avg_v69_post_delivered']
        base_energy = faults['avg_v69_post_energy_mj']
        candidate_delivery = faults[delivery_key]
        candidate_energy = faults[energy_key]
        rows = [{'id': k, 'name': GATES[k][0], 'meaning': GATES[k][1], 'passed': bool(checks[k])} for k in GATES]
        failed = []
        for k, ok in checks.items():
            if ok:
                continue
            f = FIXES.get(k, {'observation': 'Điều kiện này chưa đạt theo kết quả kiểm chứng đã khóa.', 'possible_cause': 'Chưa có log chi tiết để xác định một nguyên nhân duy nhất.', 'proposal': 'Phân tích theo nhóm seed và kịch bản, kiểm tra mã trước khi thử một phương án sửa.', 'verify': 'Khóa thông số và xác minh lại trên validation độc lập.'})
            detail = {**f, 'id': k, 'name': GATES[k][0], 'meaning': GATES[k][1]}
            if k == 'real_joint_route_updates':
                detail['actual'] = validation['true_route_changes']
                detail['threshold'] = protocol['gate']['min_actual_route_changes']
            elif k == 'mean_delivered':
                detail['actual'] = round(candidate_delivery - base_delivery, 7)
                detail['threshold'] = protocol['gate']['min_mean_delivered_gain']
                detail['unit'] = 'gói nhận trung bình sau lỗi, chênh lệch'
            elif k == 'total_energy':
                detail['actual'] = round(candidate_energy / base_energy, 7)
                detail['threshold'] = protocol['gate']['max_mean_post_total_energy_ratio']
                detail['unit'] = 'tỷ số năng lượng / đối chứng'
            failed.append(detail)
        records.append({'id': key, 'name': name, 'subtitle': subtitle, 'approved': bool(selection['approved']), 'passed': sum((bool(x) for x in checks.values())), 'total': len(checks), 'topologies': validation['topologies'], 'fault_topologies': validation['fault_topologies'], 'route_changes': validation['true_route_changes'], 'min_route_changes': protocol['gate']['min_actual_route_changes'], 'delivered_reference': base_delivery, 'delivered_candidate': candidate_delivery, 'energy_reference': base_energy, 'energy_candidate': candidate_energy, 'failed': failed, 'checks': rows, 'note': 'Synthetic benchmark; frozen decision; not an Intel Lab hardware result.'})
    return {'title': 'Phân tích không đạt kiểm chứng và hướng cải tiến', 'protocol': '15-gate synthetic validation – same frozen thresholds, candidate selection before holdout', 'records': records, 'baseline': {'name': 'Reactive ACO', 'note': 'Baseline đối chứng; không phải ứng viên phải đạt cùng 15 gate.'}, 'intel_lab': {'note': '3 biến thể ACO Intel Lab được trình bày trên 16/32/48 Monte Carlo seeds thuộc cùng một mạng; không áp dụng bộ gate 15/15 vào các CSV này.', 'interpretation': 'Một phương pháp có coverage hoặc delivery thấp hơn không tự động là thất bại validation. Nên nhìn cùng gói nhận/nhu cầu, connected coverage, mJ và tuổi thọ mô hình; chỉ kết luận pass/fail nếu có giao thức và ngưỡng khóa riêng.'}, 'integrity': 'Read-only; no sealed protocol or algorithm file modified.'}
