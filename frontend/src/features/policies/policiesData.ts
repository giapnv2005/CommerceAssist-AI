export type PolicySection = {
  id: string;
  title: string;
  summary: string;
  highlights: { label: string; value: string }[];
  clauses: { heading: string; points: string[] }[];
};

export const storePolicies: PolicySection[] = [
  {
    id: "warranty",
    title: "Chính sách bảo hành",
    summary:
      "100% sản phẩm tại TechNova là hàng chính hãng, áp dụng chế độ bảo hành theo tiêu chuẩn nhà sản xuất và trung tâm bảo hành ủy quyền tại Việt Nam.",
    highlights: [
      { label: "Điện thoại, Laptop, Tablet", value: "Bảo hành chính hãng 12 – 24 tháng" },
      { label: "Phụ kiện & Linh kiện", value: "Bảo hành chính hãng 6 – 12 tháng" },
      { label: "Cam kết xử lý", value: "Hỗ trợ máy dùng tạm nếu chờ quá 15 ngày" },
    ],
    clauses: [
      {
        heading: "Điều kiện bảo hành miễn phí",
        points: [
          "Sản phẩm còn trong thời hạn bảo hành tính từ ngày mua hàng trên hóa đơn điện tử.",
          "Lỗi phát sinh do linh kiện hoặc kỹ thuật từ nhà sản xuất.",
          "Số IMEI / Serial trên sản phẩm trùng khớp với thông tin đơn hàng và còn nguyên tem bảo hành (nếu có).",
        ],
      },
      {
        heading: "Trường hợp từ chối bảo hành miễn phí",
        points: [
          "Sản phẩm bị rơi vỡ, cấn móp, cong vênh, vào nước hoặc hóa chất do quá trình sử dụng.",
          "Tự ý tháo mở, sửa chữa tại đơn vị không thuộc hệ thống ủy quyền.",
          "Hao mòn tự nhiên theo thời gian (trầy xước vỏ, chai pin ngoài ngưỡng bảo hành hãng).",
        ],
      },
      {
        heading: "Quy trình tiếp nhận",
        points: [
          "Khách hàng mang sản phẩm đến cửa hàng TechNova hoặc tạo yêu cầu tại mục Hỗ trợ.",
          "Kỹ thuật viên kiểm tra tình trạng, lập phiếu tiếp nhận và chuyển Trung tâm Bảo hành hãng.",
          "Nếu thời gian bảo hành kéo dài quá 15 ngày, TechNova hỗ trợ mượn thiết bị tương đương hoặc đổi máy theo chính sách cam kết.",
        ],
      },
    ],
  },
  {
    id: "returns",
    title: "Chính sách đổi trả 1 đổi 1",
    summary:
      "Chính sách bao xài đổi trả minh bạch, bảo vệ quyền lợi khách hàng trong giai đoạn đầu sử dụng.",
    highlights: [
      { label: "Điện thoại, Laptop, Tablet", value: "1 đổi 1 trong 30 ngày nếu lỗi NSX" },
      { label: "Tai nghe & Phụ kiện", value: "1 đổi 1 trong 15 ngày nếu lỗi NSX" },
      { label: "Hoàn tiền", value: "Hoàn 100% nếu hết sản phẩm tương đương" },
    ],
    clauses: [
      {
        heading: "Đổi mới do lỗi nhà sản xuất",
        points: [
          "Áp dụng trong 30 ngày đầu đối với điện thoại, laptop, máy tính bảng và 15 ngày đầu đối với phụ kiện.",
          "Sản phẩm phải có lỗi phần cứng được kỹ thuật viên hoặc Trung tâm Bảo hành hãng xác nhận.",
          "Máy giữ nguyên hình thức ban đầu, không trầy xước, đầy đủ hộp, phụ kiện đi kèm và quà tặng (nếu có).",
          "Nếu cửa hàng hết máy cùng model để đổi, khách hàng được hoàn 100% giá trị đơn hàng hoặc bù chênh lệch đổi sang model khác.",
        ],
      },
      {
        heading: "Trả hàng / Đổi ý (sản phẩm không lỗi)",
        points: [
          "Hỗ trợ thu mua lại trong 30 ngày đầu với mức phí khấu trừ tối thiểu 20% giá trị hóa đơn tùy tình trạng thực tế.",
          "Không áp dụng đổi ý với các sản phẩm đã kích hoạt phần mềm bản quyền hoặc phụ kiện đã bóc seal không thể tái sử dụng.",
        ],
      },
    ],
  },
  {
    id: "shipping",
    title: "Chính sách giao hàng & Thanh toán",
    summary:
      "Giao hàng nhanh toàn quốc, đồng kiểm khi nhận hàng và hỗ trợ đa dạng phương thức thanh toán an toàn.",
    highlights: [
      { label: "Giao nhanh nội thành", value: "1 – 2 giờ (bán kính dưới 20 km)" },
      { label: "Giao toàn quốc", value: "2 – 5 ngày làm việc" },
      { label: "Phí vận chuyển", value: "Miễn phí đơn từ 5.000.000đ (dưới 5tr: 30.000đ)" },
    ],
    clauses: [
      {
        heading: "Thời gian và phạm vi giao hàng",
        points: [
          "Nội thành có cửa hàng: giao siêu nhanh 1 – 2 giờ hoặc giao tiêu chuẩn trong ngày.",
          "Tỉnh thành khác: giao qua đối tác vận chuyển uy tín trong 2 – 5 ngày làm việc, có mã vận đơn theo dõi trực tiếp trên mục Đơn hàng.",
          "Khách hàng được quyền kiểm tra ngoại quan hộp và tình trạng niêm phong trước khi thanh toán.",
        ],
      },
      {
        heading: "Phương thức thanh toán",
        points: [
          "Thanh toán khi nhận hàng (COD) bằng tiền mặt hoặc chuyển khoản cho nhân viên giao nhận.",
          "Thanh toán trực tuyến qua cổng VNPay / QR Sandbox an toàn, xác nhận đơn tự động.",
        ],
      },
    ],
  },
  {
    id: "privacy",
    title: "Chính sách bảo mật thông tin",
    summary:
      "TechNova cam kết bảo vệ dữ liệu cá nhân và lịch sử giao dịch của khách hàng theo tiêu chuẩn bảo mật hiện đại.",
    highlights: [
      { label: "Mục đích sử dụng", value: "Xử lý đơn hàng, giao nhận & bảo hành" },
      { label: "Bảo vệ tài khoản", value: "Mật khẩu băm an toàn & phiên đăng nhập bảo vệ" },
      { label: "Chia sẻ dữ liệu", value: "Không bán hay chia sẻ cho bên thứ ba trái phép" },
    ],
    clauses: [
      {
        heading: "Phạm vi thu thập & sử dụng",
        points: [
          "Chỉ thu thập thông tin cần thiết: họ tên, số điện thoại, email và địa chỉ giao hàng.",
          "Thông tin được dùng để xác nhận đơn, vận chuyển, kích hoạt bảo hành và hỗ trợ sau bán hàng.",
        ],
      },
      {
        heading: "Quyền của khách hàng",
        points: [
          "Khách hàng có thể chủ động cập nhật email, sổ địa chỉ và đổi mật khẩu bất kỳ lúc nào tại trang Hồ sơ cá nhân.",
          "Mọi yêu cầu tra soát hoặc xóa dữ liệu cá nhân đều được tiếp nhận qua mục Hỗ trợ khách hàng.",
        ],
      },
    ],
  },
];
