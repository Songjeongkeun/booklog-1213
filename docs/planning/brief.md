```json
{
  "overview": {
    "project_name": "BookLog 개인 독서 기록 관리 서비스",
    "team_name": "BookLog 프로젝트팀",
    "team_members": [
      "기획 담당자",
      "화면 설계 담당자",
      "개발 담당자",
      "테스트 담당자",
      "배포 담당자"
    ],
    "written_on": "2026-12-13",
    "summary": "회원이 개인 계정으로 로그인하여 본인의 도서를 등록하고 조회, 수정, 삭제하며 독서 진행 상태를 관리하는 독립형 웹서비스다. 통합 Agent 검증용 가상 프로젝트 요구사항이다."
  },
  "user_problem": {
    "target_users": "개인 독서 기록을 관리하려는 일반 사용자",
    "usage_context": "읽을 책을 등록하고 독서 진행 상황을 확인하거나 수정할 때 이용한다.",
    "current_method": "메모장이나 종이에 책 제목과 읽은 페이지를 기록한다.",
    "pain_points": "기록이 흩어져 이전 독서 내역을 찾기 어렵고 진행 상태를 수동으로 관리해야 한다.",
    "evidence": [
      "가상 테스트 조건에서 도서 등록부터 독서 상태 확인까지 평균 5분이 걸린다."
    ]
  },
  "goals": {
    "expected_change": "개인 도서 정보와 독서 상태를 한 곳에서 관리한다.",
    "metrics": [
      {
        "name": "도서 등록부터 독서 상태 확인까지 걸리는 평균 시간",
        "current_value": "가상 테스트 기준 평균 5분",
        "target_value": "출시 후 평균 2분 이하",
        "measurement_method": "동일한 도서 등록 및 상태 확인 작업의 소요 시간을 측정하여 평균을 계산한다.",
        "measurement_timing": "로컬 시범 출시 1주 후"
      }
    ]
  },
  "release_scope": {
    "features": [
      {
        "id": "FEAT-001",
        "name": "회원가입",
        "behavior_and_value": "신규 사용자가 아이디와 비밀번호를 입력하여 개인 계정을 생성한다.",
        "priority": "P0",
        "included_in_release": true,
        "done_criteria": [
          "유효한 아이디와 비밀번호로 가입하면 고유 계정을 생성하고 로그인 화면으로 이동한다.",
          "이미 등록된 아이디 또는 유효하지 않은 입력값으로는 계정을 생성하지 않는다."
        ]
      },
      {
        "id": "FEAT-002",
        "name": "로그인",
        "behavior_and_value": "등록된 회원이 아이디와 비밀번호로 로그인한다.",
        "priority": "P0",
        "included_in_release": true,
        "done_criteria": [
          "올바른 인증 정보로 로그인하면 서버 세션을 생성하고 도서 목록 화면으로 이동한다.",
          "잘못된 인증 정보로는 세션을 생성하지 않는다."
        ]
      },
      {
        "id": "FEAT-003",
        "name": "로그아웃",
        "behavior_and_value": "로그인한 회원이 현재 세션을 종료한다.",
        "priority": "P0",
        "included_in_release": true,
        "done_criteria": [
          "로그아웃하면 현재 서버 세션을 무효화하고 인증 쿠키를 제거한 뒤 로그인 화면으로 이동한다.",
          "종료된 세션으로 보호된 화면이나 API에 다시 접근할 수 없다."
        ]
      },
      {
        "id": "FEAT-004",
        "name": "도서 등록",
        "behavior_and_value": "회원이 제목, 저자, 전체 페이지 수를 입력하여 본인의 도서를 등록한다.",
        "priority": "P0",
        "included_in_release": true,
        "done_criteria": [
          "유효한 필수값으로 등록하면 고유 도서 ID와 소유자 계정 ID를 저장하고 도서 상세 화면으로 이동한다.",
          "신규 도서의 읽은 페이지 수는 0이며 독서 상태는 읽을 예정으로 표시한다."
        ]
      },
      {
        "id": "FEAT-005",
        "name": "도서 조회",
        "behavior_and_value": "회원이 본인의 도서 목록과 선택한 도서의 상세 정보를 확인한다.",
        "priority": "P0",
        "included_in_release": true,
        "done_criteria": [
          "본인의 도서만 조회할 수 있으며 목록은 수정 시각 내림차순, 동일 시각이면 도서 ID 내림차순으로 정렬한다.",
          "상세 화면에는 제목, 저자, 전체 페이지 수, 읽은 페이지 수, 독서 상태를 표시하며 등록된 도서가 없으면 빈 목록 안내를 표시한다."
        ]
      },
      {
        "id": "FEAT-006",
        "name": "도서 정보 수정",
        "behavior_and_value": "회원이 본인 도서의 제목, 저자, 전체 페이지 수를 수정한다.",
        "priority": "P0",
        "included_in_release": true,
        "done_criteria": [
          "유효한 입력으로 수정하면 도서 ID와 소유자 계정 ID를 유지하면서 변경 내용을 저장하고 상세 화면에 반영한다.",
          "전체 페이지 수를 현재 읽은 페이지 수보다 작게 변경하거나 입력 범위를 위반하면 기존 내용을 유지한다."
        ]
      },
      {
        "id": "FEAT-007",
        "name": "도서 삭제",
        "behavior_and_value": "회원이 본인 도서를 삭제한다.",
        "priority": "P0",
        "included_in_release": true,
        "done_criteria": [
          "상세 화면에서 삭제 확인 후 삭제하면 해당 도서와 독서 진행 정보를 영구 삭제하고 목록으로 이동한다.",
          "삭제를 취소하면 데이터를 유지하며 삭제된 도서는 다시 조회하거나 변경할 수 없다."
        ]
      },
      {
        "id": "FEAT-008",
        "name": "독서 상태 관리",
        "behavior_and_value": "회원이 본인 도서의 읽은 페이지 수를 변경하고 현재 독서 상태를 확인한다.",
        "priority": "P0",
        "included_in_release": true,
        "done_criteria": [
          "읽은 페이지 수를 0 이상 전체 페이지 수 이하의 정수로 저장하고 독서 상태를 자동 계산하여 표시한다.",
          "범위를 벗어난 값을 거부하고 기존 읽은 페이지 수와 독서 상태를 유지한다."
        ]
      }
    ],
    "out_of_scope": [
      "관리자 기능",
      "소셜 로그인",
      "이메일 인증",
      "비밀번호 변경 및 재설정",
      "회원 탈퇴",
      "도서 검색 및 필터링",
      "외부 도서 정보 연동",
      "감상 기록",
      "독서 목표",
      "통계",
      "결제",
      "알림"
    ],
    "supported_platforms": [
      "PC 웹 브라우저",
      "모바일 웹 브라우저"
    ],
    "project_type": "일반 사용자 대상 웹서비스",
    "tech_stack": [
      {
        "area": "프론트엔드",
        "choice": "React, TypeScript, Vite",
        "reason": "입력 폼과 도서 관리 화면을 구현한다.",
        "origin": "explicit"
      },
      {
        "area": "백엔드",
        "choice": "Python, FastAPI, Pydantic",
        "reason": "REST API, 서버 입력 검증 및 권한 검증을 구현한다.",
        "origin": "explicit"
      },
      {
        "area": "데이터베이스",
        "choice": "SQLite, SQLAlchemy",
        "reason": "별도의 데이터베이스 서버 없이 데이터를 영속적으로 저장한다.",
        "origin": "explicit"
      },
      {
        "area": "인증·인가",
        "choice": "Argon2id, 서버 세션, HttpOnly 쿠키, FastAPI Depends",
        "reason": "자체 계정으로 인증하고 서버에서 세션 및 도서 소유권을 검증한다.",
        "origin": "explicit"
      }
    ],
    "service_components_and_integrations": "React 프론트엔드, FastAPI 백엔드, SQLite 파일로 구성한다. 외부 서비스나 외부 API는 사용하지 않는다. 검증에는 pytest, Vitest, Playwright를 사용한다.",
    "access_install_and_run": "Docker Compose로 프론트엔드와 백엔드를 실행하고 http://localhost:8080 에서 접속한다. 브라우저와 API는 동일 출처로 제공하며 백엔드 API를 별도 공개 포트로 노출하지 않는다. SQLite 파일은 영속 볼륨에 저장한다. 사내망, 회사 계정, VPN, 외부 인증 서버, 클라우드 계정, 유료 서비스는 필요하지 않다. 로컬 HTTP 시범 배포 전용이며 외부 공개 배포는 제외한다."
  },
  "user_experience": {
    "flow": "신규 사용자는 회원가입 후 로그인한다. 회원은 도서 목록에서 도서를 등록하거나 선택하여 상세 정보를 확인한다. 상세 화면에서 도서 수정, 독서 상태 변경, 삭제를 수행할 수 있다. 도서 등록 및 수정 후 상세 화면으로 이동하고 삭제 후 목록으로 이동한다. 회원은 보호된 모든 화면에서 로그아웃할 수 있다. 위 화면 정의에 맞춰 한국어 반응형 웹 화면을 설계한다.",
    "screens": [
      {
        "id": null,
        "screen_or_step": "회원가입 화면",
        "displayed_information": "아이디 및 비밀번호 입력란, 가입 버튼, 로그인 이동 링크, 입력 오류 안내",
        "input_fields": [
          "아이디",
          "비밀번호"
        ],
        "user_action": "계정을 생성하거나 로그인 화면으로 이동한다.",
        "next_screen": "로그인 화면",
        "related_features": [
          "FEAT-001"
        ]
      },
      {
        "id": null,
        "screen_or_step": "로그인 화면",
        "displayed_information": "아이디 및 비밀번호 입력란, 로그인 버튼, 회원가입 이동 링크, 인증 오류 안내",
        "input_fields": [
          "아이디",
          "비밀번호"
        ],
        "user_action": "로그인하거나 회원가입 화면으로 이동한다.",
        "next_screen": "도서 목록 화면 또는 회원가입 화면",
        "related_features": [
          "FEAT-002",
          "FEAT-001"
        ]
      },
      {
        "id": null,
        "screen_or_step": "도서 목록 화면",
        "displayed_information": "현재 회원 아이디, 도서 제목, 저자, 독서 상태, 도서 등록 버튼, 로그아웃 버튼, 빈 목록 안내",
        "input_fields": [],
        "user_action": "도서를 선택하거나 등록하거나 로그아웃한다.",
        "next_screen": "도서 상세 화면 또는 도서 등록 및 수정 화면 또는 로그인 화면",
        "related_features": [
          "FEAT-005",
          "FEAT-004",
          "FEAT-003"
        ]
      },
      {
        "id": null,
        "screen_or_step": "도서 등록 및 수정 화면",
        "displayed_information": "제목, 저자, 전체 페이지 수 입력란, 저장 버튼, 취소 버튼, 로그아웃 버튼, 입력 오류 안내",
        "input_fields": [
          "제목",
          "저자",
          "전체 페이지 수"
        ],
        "user_action": "신규 도서를 등록하거나 기존 도서를 수정한다. 취소하면 변경하지 않고 등록 시 목록, 수정 시 상세 화면으로 돌아간다.",
        "next_screen": "도서 상세 화면 또는 도서 목록 화면 또는 로그인 화면",
        "related_features": [
          "FEAT-004",
          "FEAT-006",
          "FEAT-003"
        ]
      },
      {
        "id": null,
        "screen_or_step": "도서 상세 화면",
        "displayed_information": "제목, 저자, 전체 페이지 수, 읽은 페이지 수, 독서 상태, 진행 상태 저장 버튼, 수정 버튼, 삭제 버튼, 삭제 확인 안내, 목록 이동 버튼, 로그아웃 버튼",
        "input_fields": [
          "읽은 페이지 수"
        ],
        "user_action": "독서 진행 정보를 저장하거나 도서 정보를 수정하거나 삭제한다. 목록으로 이동하거나 로그아웃할 수 있다.",
        "next_screen": "도서 상세 화면 또는 도서 등록 및 수정 화면 또는 도서 목록 화면 또는 로그인 화면",
        "related_features": [
          "FEAT-005",
          "FEAT-006",
          "FEAT-007",
          "FEAT-008",
          "FEAT-003"
        ]
      }
    ],
    "design_links": []
  },
  "policies": {
    "eligibility_and_permissions": "회원가입과 로그인은 비로그인 사용자도 이용할 수 있다. 나머지 기능은 유효한 세션이 있는 회원만 이용한다. 모든 계정은 동일한 회원 권한을 갖는다. 서버는 세션에서 소유자를 확인하며 클라이언트가 전달한 소유자 ID를 신뢰하지 않는다. 타인의 도서에 대한 조회, 수정, 삭제 및 독서 상태 변경은 모두 금지한다. 보호 화면에 비로그인 상태로 접근하면 로그인 화면으로 이동한다.",
    "behavior_and_state_changes": "독서 상태는 읽을 예정, 읽는 중, 완독 세 종류다. 읽은 페이지 수가 0이면 읽을 예정, 0보다 크고 전체 페이지 수보다 작으면 읽는 중, 전체 페이지 수와 같으면 완독이다. 상태는 페이지 수로 자동 계산하며 별도로 직접 입력하지 않는다. 읽은 페이지 수는 허용 범위 내에서 증가 또는 감소할 수 있다. 전체 페이지 수 변경 후에도 상태를 다시 계산한다. 동일 제목과 저자의 도서는 별개 기록으로 등록할 수 있다. 회원가입 성공만으로 로그인되지 않는다. 서버 세션은 로그인 성공부터 60분 동안 유효하며 자동 갱신하지 않는다. 로그인 성공 시 새 세션을 발급하고 현재 브라우저의 기존 세션이 있다면 무효화한다. 인증 쿠키는 HttpOnly 및 SameSite=Lax로 설정한다. 로컬 HTTP에서는 Secure 속성을 사용하지 않으며 외부 공개 시에는 HTTPS와 Secure 쿠키가 필요하다. 모든 상태 변경 요청은 동일 출처를 서버에서 검증하고 인증이 필요한 상태 변경 요청은 세션에 연결된 CSRF 토큰도 검증한다. CSRF 토큰은 인증된 화면을 다시 불러올 때도 얻을 수 있어야 한다.",
    "exceptions": [
      {
        "condition": "이미 사용 중인 아이디로 가입한다.",
        "system_response": "신규 계정을 생성하지 않는다.",
        "user_guidance": "이미 사용 중인 아이디입니다.",
        "recovery": "다른 아이디를 입력한다.",
        "related_features": [
          "FEAT-001"
        ]
      },
      {
        "condition": "필수 입력값이 누락되거나 허용 범위를 위반한다.",
        "system_response": "저장하지 않고 입력 오류를 표시한다.",
        "user_guidance": "입력값을 확인해 주세요.",
        "recovery": "유효한 값으로 수정한다.",
        "related_features": [
          "FEAT-001",
          "FEAT-004",
          "FEAT-006",
          "FEAT-008"
        ]
      },
      {
        "condition": "아이디 또는 비밀번호가 올바르지 않거나 누락된다.",
        "system_response": "세션을 생성하지 않고 계정 존재 여부를 공개하지 않는다.",
        "user_guidance": "아이디 또는 비밀번호를 확인해 주세요.",
        "recovery": "올바른 인증 정보를 입력한다.",
        "related_features": [
          "FEAT-002"
        ]
      },
      {
        "condition": "세션이 없거나 만료되었거나 로그아웃으로 무효화되었다.",
        "system_response": "보호된 API 접근을 거부하고 데이터를 반환하거나 변경하지 않는다.",
        "user_guidance": "로그인해 주세요.",
        "recovery": "로그인 화면에서 다시 로그인한다.",
        "related_features": [
          "FEAT-003",
          "FEAT-004",
          "FEAT-005",
          "FEAT-006",
          "FEAT-007",
          "FEAT-008"
        ]
      },
      {
        "condition": "타인의 도서 또는 존재하지 않는 도서에 접근한다.",
        "system_response": "조회 및 변경을 거부하고 두 경우를 구별할 수 있는 정보를 공개하지 않는다.",
        "user_guidance": "해당 도서를 찾을 수 없습니다.",
        "recovery": "본인의 도서 목록에서 유효한 도서를 선택한다.",
        "related_features": [
          "FEAT-005",
          "FEAT-006",
          "FEAT-007",
          "FEAT-008"
        ]
      },
      {
        "condition": "본인의 도서 목록에 등록된 도서가 없다.",
        "system_response": "오류가 아닌 빈 목록으로 응답한다.",
        "user_guidance": "등록된 도서가 없습니다.",
        "recovery": "도서 등록 버튼으로 새 도서를 등록할 수 있다.",
        "related_features": [
          "FEAT-005",
          "FEAT-004"
        ]
      },
      {
        "condition": "상태 변경 요청의 출처 검증 또는 필요한 CSRF 검증에 실패한다.",
        "system_response": "요청을 거부하고 계정, 세션 및 도서 데이터를 변경하지 않는다.",
        "user_guidance": "요청을 처리할 수 없습니다.",
        "recovery": "정상 서비스 화면에서 요청을 다시 실행한다.",
        "related_features": [
          "FEAT-001",
          "FEAT-002",
          "FEAT-003",
          "FEAT-004",
          "FEAT-006",
          "FEAT-007",
          "FEAT-008"
        ]
      },
      {
        "condition": "데이터베이스 저장 중 오류가 발생한다.",
        "system_response": "실패한 트랜잭션을 롤백하고 이전 확정 데이터를 유지한다.",
        "user_guidance": "저장에 실패했습니다. 다시 시도해 주세요.",
        "recovery": "최신 상태를 확인한 뒤 다시 요청한다.",
        "related_features": [
          "FEAT-001",
          "FEAT-002",
          "FEAT-003",
          "FEAT-004",
          "FEAT-006",
          "FEAT-007",
          "FEAT-008"
        ]
      }
    ],
    "open_considerations": []
  },
  "data_rules": {
    "fields": [
      {
        "name": "계정 ID",
        "purpose": "로그인 및 계정 식별",
        "source": "회원가입과 로그인 시 사용자 입력",
        "format_and_structure": "영문 소문자 및 숫자로만 구성한 4~20자 문자열, 고유값",
        "required": true,
        "related_features": [
          "FEAT-001",
          "FEAT-002",
          "FEAT-003"
        ]
      },
      {
        "name": "비밀번호",
        "purpose": "계정 생성 및 로그인 인증 입력",
        "source": "회원가입과 로그인 시 사용자 입력",
        "format_and_structure": "공백 없는 8~64자 문자열, 대소문자 구분, 원문 저장하지 않음",
        "required": true,
        "related_features": [
          "FEAT-001",
          "FEAT-002"
        ]
      },
      {
        "name": "비밀번호 해시",
        "purpose": "비밀번호 인증 검증",
        "source": "회원가입 시 서버에서 Argon2id로 생성",
        "format_and_structure": "해시 문자열",
        "required": true,
        "related_features": [
          "FEAT-001",
          "FEAT-002"
        ]
      },
      {
        "name": "세션 토큰",
        "purpose": "브라우저 인증 상태 식별",
        "source": "로그인 성공 시 서버 자동 생성",
        "format_and_structure": "충분한 난수로 생성한 고유 문자열, 인증 쿠키에 전달",
        "required": true,
        "related_features": [
          "FEAT-002",
          "FEAT-003",
          "FEAT-004",
          "FEAT-005",
          "FEAT-006",
          "FEAT-007",
          "FEAT-008"
        ]
      },
      {
        "name": "세션 토큰 해시",
        "purpose": "서버에서 인증 토큰 검증",
        "source": "세션 토큰을 서버에서 해시 처리",
        "format_and_structure": "고유 해시 문자열",
        "required": true,
        "related_features": [
          "FEAT-002",
          "FEAT-003"
        ]
      },
      {
        "name": "세션 만료 시각",
        "purpose": "세션 유효기간 확인",
        "source": "로그인 성공 시 서버 자동 생성",
        "format_and_structure": "UTC 날짜와 시각",
        "required": true,
        "related_features": [
          "FEAT-002",
          "FEAT-003"
        ]
      },
      {
        "name": "CSRF 토큰",
        "purpose": "인증된 상태 변경 요청 검증",
        "source": "서버 자동 생성, 인증 세션에 연결",
        "format_and_structure": "충분한 난수로 생성한 문자열",
        "required": true,
        "related_features": [
          "FEAT-002",
          "FEAT-003",
          "FEAT-004",
          "FEAT-006",
          "FEAT-007",
          "FEAT-008"
        ]
      },
      {
        "name": "도서 ID",
        "purpose": "도서 식별",
        "source": "도서 등록 시 서버 자동 생성",
        "format_and_structure": "양의 정수, 고유값",
        "required": true,
        "related_features": [
          "FEAT-004",
          "FEAT-005",
          "FEAT-006",
          "FEAT-007",
          "FEAT-008"
        ]
      },
      {
        "name": "소유자 계정 ID",
        "purpose": "도서 소유권 검증",
        "source": "도서 등록 시 인증된 계정에서 서버 자동 설정",
        "format_and_structure": "등록된 계정 ID 참조",
        "required": true,
        "related_features": [
          "FEAT-004",
          "FEAT-005",
          "FEAT-006",
          "FEAT-007",
          "FEAT-008"
        ]
      },
      {
        "name": "제목",
        "purpose": "도서 제목 표시",
        "source": "사용자 입력",
        "format_and_structure": "앞뒤 공백 제거 후 1~100자 문자열",
        "required": true,
        "related_features": [
          "FEAT-004",
          "FEAT-005",
          "FEAT-006"
        ]
      },
      {
        "name": "저자",
        "purpose": "도서 저자 표시",
        "source": "사용자 입력",
        "format_and_structure": "앞뒤 공백 제거 후 1~80자 문자열",
        "required": true,
        "related_features": [
          "FEAT-004",
          "FEAT-005",
          "FEAT-006"
        ]
      },
      {
        "name": "전체 페이지 수",
        "purpose": "도서 분량 및 독서 범위 확인",
        "source": "사용자 입력",
        "format_and_structure": "1~10000 범위의 정수",
        "required": true,
        "related_features": [
          "FEAT-004",
          "FEAT-005",
          "FEAT-006",
          "FEAT-008"
        ]
      },
      {
        "name": "읽은 페이지 수",
        "purpose": "독서 진행 상황 기록",
        "source": "신규 도서 등록 시 서버에서 0으로 설정, 이후 사용자 입력",
        "format_and_structure": "0 이상 전체 페이지 수 이하의 정수",
        "required": true,
        "related_features": [
          "FEAT-004",
          "FEAT-005",
          "FEAT-006",
          "FEAT-008"
        ]
      },
      {
        "name": "독서 상태",
        "purpose": "현재 독서 상태 표시",
        "source": "서버에서 전체 페이지 수와 읽은 페이지 수로 계산",
        "format_and_structure": "읽을 예정, 읽는 중, 완독 중 하나, 별도 저장하지 않음",
        "required": true,
        "related_features": [
          "FEAT-004",
          "FEAT-005",
          "FEAT-006",
          "FEAT-008"
        ]
      },
      {
        "name": "수정 시각",
        "purpose": "도서 목록 정렬 및 최종 변경 시점 확인",
        "source": "도서 등록, 정보 수정, 독서 진행 변경 시 서버 자동 기록",
        "format_and_structure": "UTC 날짜와 시각",
        "required": true,
        "related_features": [
          "FEAT-004",
          "FEAT-005",
          "FEAT-006",
          "FEAT-008"
        ]
      }
    ],
    "storage_and_management": "계정과 도서 및 독서 진행 정보는 SQLite에 저장하며 자동 삭제하지 않는다. 사용자가 도서를 삭제하면 해당 도서와 진행 정보를 영구 삭제한다. 세션 만료 또는 로그아웃 후 해당 세션은 인증에 사용할 수 없다. 비밀번호와 세션 토큰의 원문은 데이터베이스나 로그에 저장하지 않고 일반 조회 응답에도 노출하지 않는다. 도서 ID와 소유자 계정 ID는 등록 이후 변경할 수 없다. 컨테이너 재생성 후에도 계정 및 도서 데이터가 유지되어야 한다.",
    "input_validation": "사용자 입력은 서버에서 필수 여부, 자료형 및 허용 범위를 검증한다. 제목과 저자는 앞뒤 공백 제거 후 검증하고 아이디와 비밀번호는 입력값을 임의로 변경하지 않는다. 읽은 페이지 수는 전체 페이지 수를 초과할 수 없으며 소수는 허용하지 않는다. 데이터 항목의 필수 여부는 해당 데이터가 존재하는 계정, 세션, 도서 또는 요청에 적용하며 모든 화면에서 직접 입력해야 한다는 뜻이 아니다. 클라이언트에서도 입력 오류를 안내하되 서버 검증을 대체하지 않는다.",
    "error_and_integrity_handling": "계정 ID의 고유성을 보장한다. 도서 소유자는 유효한 계정을 참조한다. 도서 변경 시 서버에서 소유권과 페이지 범위를 검증하고 트랜잭션으로 저장한다. 저장 실패 시 롤백하며 실패한 요청으로 기존 데이터가 변경되어서는 안 된다."
  },
  "release_plan": {
    "milestones": [
      {
        "stage": "로컬 시범 출시",
        "schedule": "개발 종료 후 1주 이내",
        "owner": "BookLog 프로젝트팀",
        "deliverable": "실행 가능한 웹서비스, 화면 설계 결과, 실행 및 배포 안내서, 기능 및 권한 테스트 결과서",
        "completion_criteria": "출시 포함 기능 8개와 완료 기준 16개를 충족하고 Docker Compose 실행, 브라우저 접속, 프론트엔드와 백엔드 연동, 데이터 저장 및 재실행 후 데이터 보존 검증을 통과한다."
      }
    ],
    "pre_launch_checks": [
      "서로 다른 회원 계정으로 회원가입과 로그인, 중복 가입 거부, 잘못된 로그인 거부, 본인 도서 등록 및 조회, 도서 정보 수정, 페이지 범위 검증, 읽을 예정에서 읽는 중과 완독으로의 상태 변화 및 역전환, 타인 도서 접근 거부, 삭제 취소 및 삭제 성공, 로그아웃 후 접근 거부, 세션 만료, CSRF 검증, 저장 실패 롤백, 컨테이너 재생성 후 데이터 유지, 모바일 및 PC 화면 동작을 확인한다. 새 환경에서 외부 서비스 계정 없이 실행할 수 있어야 한다."
    ],
    "post_launch_checks": [
      "로컬 시범 출시 1주 후 동일한 도서 등록 및 독서 상태 확인 작업을 측정하여 평균 2분 이하 달성 여부를 확인한다."
    ],
    "glossary_and_references": [
      {
        "name": "완독",
        "definition": "읽은 페이지 수가 전체 페이지 수와 일치하는 독서 상태다.",
        "url": null
      }
    ]
  }
}
```