"""报销材料契约；所有不确定信息显式为空，不从金额或菜名猜测事实。"""
from datetime import date, datetime, time, timezone, timedelta
from decimal import Decimal
from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator

Money = Annotated[Decimal, Field(ge=0, le=999999999, decimal_places=2)]
Count = Annotated[int, Field(ge=0, le=10000)]
Kind = Literal['application', 'invoice', 'menu', 'alcohol', 'supplement', 'bundle']
MaterialKind = Literal['application', 'invoice', 'menu', 'alcohol', 'supplement']
Answer = Literal['unknown', 'yes', 'no']


class Form(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra='forbid')

    @field_validator('*', mode='after')
    @classmethod
    def local_business_time(cls, value):
        """所有业务时间统一为北京时间，无时区的纸面时间按本地业务时间解释。"""
        if isinstance(value, datetime) and value.tzinfo is not None:
            return value.astimezone(timezone(timedelta(hours=8))).replace(tzinfo=None)
        if isinstance(value, time) and value.tzinfo is not None:
            raise ValueError('用餐时刻请填写北京时间，不带时区')
        return value


class Person(Form):
    name: str = Field(default='', max_length=100, title='姓名')
    organization: str = Field(default='', max_length=200, title='单位')
    identity: str = Field(default='', max_length=100, title='人工确认的人员标识', description='同名时填写内部人员编号等，无依据留空')
    position: str = Field(default='', max_length=100, title='职务')


class Approval(Form):
    node: str = Field(default='', max_length=100, title='审批节点')
    person: str = Field(default='', max_length=100, title='审批人')
    at: datetime | None = Field(default=None, title='审批时间')
    opinion: str = Field(default='', max_length=500, title='审批意见')
    approved: Answer = Field(default='unknown', title='是否有效同意')
    required: bool = Field(default=False, title='人工确认：必要审批节点')


class Document(Form):
    raw_text: str = Field(default='', max_length=40000, title='完整识别文字（修改不自动改变明细）')
    readable: Answer = Field(default='unknown', title='页面是否完整可读')
    belongs: Answer = Field(default='unknown', title='是否属于本次接待')
    notes: str = Field(default='', max_length=4000, title='备注及疑点')


class PlannedAlcohol(Form):
    bottle_ml: Annotated[Decimal, Field(gt=0, le=100000)] | None = Field(default=None, title='单瓶容量（毫升）')
    bottle_price: Money | None = Field(default=None, title='单瓶售价（元）')
    price_is_sale: bool = Field(default=False, title='已核实为售价，非库存成本')
    alcohol_type: str = Field(default='', max_length=100, title='酒水类型')
    brand: str = Field(default='', max_length=200, title='品牌')
    unit_price: Money | None = Field(default=None, title='单价')
    amount: Money | None = Field(default=None, title='合计')
    remark: str = Field(default='', max_length=1000, title='备注')
    name: str = Field(default='', max_length=200, title='酒品名称')
    specification: str = Field(default='', max_length=100, title='规格')
    quantity: Annotated[Decimal, Field(gt=0, le=10000, decimal_places=3)] | None = Field(default=None, title='申请数量')


class Application(Document):
    reception_location: str = Field(default='', max_length=200, title='招待地点')
    related_process: str = Field(default='', max_length=500, title='关联流程（备案申请）')
    related_process_verified: Answer = Field(default='unknown', title='已核实关联备案属于本次接待')
    filing_evidence: str = Field(default='', max_length=1000, title='备案核实依据（编号、材料及对应关系）')
    application_date: date | None = Field(default=None, title='申请日期')
    reception_contact: str = Field(default='', max_length=100, title='接待联系人')
    customer_contact: str = Field(default='', max_length=100, title='客户联系人')
    accommodation: str = Field(default='', max_length=100, title='住宿')
    accommodation_location: str = Field(default='', max_length=200, title='住宿地点')
    accommodation_count: Count | None = Field(default=None, title='住宿人数')
    accommodation_budget: Money | None = Field(default=None, title='预算金额（住宿）')
    transfer_location: str = Field(default='', max_length=200, title='接送地点')
    car_rental: str = Field(default='', max_length=100, title='租车情况')
    car_rental_budget: Money | None = Field(default=None, title='租车预算金额')
    souvenir_name: str = Field(default='', max_length=200, title='纪念品名')
    souvenir_count: Count | None = Field(default=None, title='赠送人数')
    souvenir_budget: Money | None = Field(default=None, title='预算金额（纪念品）')
    welcome_location: str = Field(default='', max_length=200, title='迎接地点')
    preparation_meeting_room: Answer = Field(default='unknown', title='接待准备：会议室')
    preparation_photography: Answer = Field(default='unknown', title='接待准备：拍照')
    preparation_minutes: Answer = Field(default='unknown', title='接待准备：会议记录')
    estimated_meal_amount: Money | None = Field(default=None, title='预计用餐费用')
    estimated_total_amount: Money | None = Field(default=None, title='预计总费用')
    settlement_department: str = Field(default='', max_length=200, title='费用结算部门')
    actual_meal_amount: Money | None = Field(default=None, title='实际用餐金额')
    alcohol_return: str = Field(default='', max_length=200, title='酒水回库')
    alcohol_return_quantity: Annotated[Decimal, Field(ge=0, le=10000, decimal_places=3)] | None = Field(default=None, title='回库数量')
    filing_status: str = Field(default='', max_length=2000, title='备案统计')
    filing_records: list[Approval] = Field(default_factory=list, max_length=100, title='备案统计记录')
    number: str = Field(default='', max_length=100, title='申请编号')
    department: str = Field(default='', max_length=100, title='申请部门')
    applicant: str = Field(default='', max_length=100, title='申请人')
    submitted_at: datetime | None = Field(default=None, title='申请发起时间')
    reception_date: date | None = Field(default=None, title='接待日期')
    dining_time: time | None = Field(default=None, title='用餐时间')
    meal: Literal['unknown', 'breakfast', 'lunch', 'dinner'] = Field(default='unknown', title='餐次')
    organization: str = Field(default='', max_length=200, title='接待单位')
    reason: str = Field(default='', max_length=2000, title='接待事由')
    recipient_type: Literal['unknown', 'eligible', 'prohibited', 'municipal_soe'] = Field(default='unknown', title='接待对象性质（有依据时确认）')
    eligibility_basis: str = Field(default='', max_length=2000, title='接待对象及事由的制度适用依据')
    level: Literal['unknown', 'A', 'B', 'C', 'employee'] = Field(default='unknown', title='接待级别')
    guests: Count | None = Field(default=None, title='接待人数')
    hosts: Count | None = Field(default=None, title='陪同人数')
    guest_list: list[Person] = Field(default_factory=list, max_length=200, title='接待人员名单')
    host_list: list[Person] = Field(default_factory=list, max_length=200, title='陪同人员名单')
    guest_list_complete: Answer = Field(default='unknown', title='接待名单是否完整')
    host_list_complete: Answer = Field(default='unknown', title='陪同名单是否完整')
    budget: Money | None = Field(default=None, title='申请预算')
    budget_scope: Literal['unknown', 'meal', 'meal_and_alcohol'] = Field(default='unknown', title='预算费用范围')
    uses_alcohol: Answer = Field(default='unknown', title='申请是否使用酒水')
    estimated_alcohol_amount: Money | None = Field(default=None, title='预计酒水总金额', description='单位：元。原件未填写时留空，明确填写0时保留0。')
    alcohol_details: str = Field(default='', max_length=1000, title='申请酒水品种及数量')
    alcohol_items: list[PlannedAlcohol] = Field(default_factory=list, max_length=100, title='申请酒水品种数量明细')
    approvals: list[Approval] = Field(default_factory=list, max_length=100, title='审批记录')


class Invoice(Document):
    code: str = Field(default='', max_length=100, title='发票代码（有代码的票种填写）')
    continuation: bool = Field(default=False, title='人工确认：本页为同一附件内同号码发票的续页')
    number: str = Field(default='', max_length=100, title='发票号码')
    issued_on: date | None = Field(default=None, title='开票日期')
    buyer: str = Field(default='', max_length=200, title='购买方名称')
    seller: str = Field(default='', max_length=200, title='销售方名称')
    net: Money | None = Field(default=None, title='不含税金额')
    tax: Money | None = Field(default=None, title='税额')
    total: Money | None = Field(default=None, title='价税合计')
    signature_count: Annotated[int, Field(ge=0, le=20)] | None = Field(default=None, title='可辨认的不同人员签字痕迹数')
    signature_evidence: str = Field(default='', max_length=1000, title='签字位置与判读说明')


class Dish(Form):
    name: str = Field(default='', max_length=200, title='菜品／收费项')
    match_name: str = Field(default='', max_length=200, title='人工确认的同菜名称（选填）')
    specification: str = Field(default='', max_length=100, title='规格')
    unit: str = Field(default='', max_length=30, title='计价单位')
    unit_price: Money | None = Field(default=None, title='单价')
    quantity: Annotated[Decimal, Field(gt=0, le=10000, decimal_places=3)] | None = Field(default=None, title='数量')
    amount: Money | None = Field(default=None, title='行金额')
    source_amount: Money | None = Field(default=None, title='原单识别行金额')
    pricing_confirmed: bool = Field(default=False, title='人工确认：数量与单价单位一致')
    amount_confirmed: bool = Field(default=False, title='人工确认：此数值为行金额')
    risk: Literal['unknown', 'none', 'protected_suspected', 'luxury_suspected', 'prohibited', 'cigarette', 'poker', 'beverage'] = Field(default='unknown', title='食材／消费风险')
    alcohol_type: Literal['unknown', 'none', 'white', 'red', 'other'] = Field(default='unknown', title='酒水类型')
    bottle_ml: Annotated[Decimal, Field(gt=0, le=100000)] | None = Field(default=None, title='单瓶容量（毫升）')
    bottle_price: Money | None = Field(default=None, title='已确认的单瓶售价')
    price_is_sale: bool = Field(default=False, title='人工确认：价格为售价，非库存成本')
    evidence: str = Field(default='', max_length=1000, title='原文位置／判断依据')


class Menu(Document):
    restaurant: str = Field(default='', max_length=200, title='菜单饭店名')
    stamp: str = Field(default='', max_length=200, title='盖章名称')
    merchant_key: str = Field(default='', max_length=200, title='人工确认的同店标识（含门店）')
    dining_date: date | None = Field(default=None, title='菜单日期')
    dining_time: time | None = Field(default=None, title='菜单用餐时间')
    meal: Literal['unknown', 'breakfast', 'lunch', 'dinner'] = Field(default='unknown', title='菜单餐次')
    diners: Count | None = Field(default=None, title='菜单人数（续页不重复相加）')
    diners_scope: Literal['unknown', 'total', 'group'] = Field(default='unknown', title='菜单人数含义（总人数或明确不重叠分桌人数）')
    items: list[Dish] = Field(default_factory=list, max_length=300, title='菜品及其他收费明细')

    @field_validator('items', mode='before')
    @classmethod
    def default_menu_quantities(cls, rows):
        """菜单未注明数量和单位时按确认口径填1份，不影响领用单。"""
        if not isinstance(rows, list): return rows
        result=[]
        for row in rows:
            if not isinstance(row, dict):
                result.append(row); continue
            item=dict(row); defaults=[]
            if item.get('quantity') in (None, ''):
                item['quantity']=1; defaults.append('数量默认1')
            if not str(item.get('unit') or '').strip():
                item['unit']='份'; defaults.append('计价单位默认份')
            if defaults:
                item['evidence']=(str(item.get('evidence') or '')+'；'+ '、'.join(defaults))[:1000]
            result.append(item)
        return result

    discount: Money | None = Field(default=Decimal('0'), title='优惠／抹零金额')

    @field_validator('discount', mode='before')
    @classmethod
    def default_menu_discount(cls, value):
        return Decimal('0') if value is None or isinstance(value, str) and not value.strip() else value

    total: Money | None = Field(default=None, title='菜单总金额')
    style_description: str = Field(default='', max_length=2000, title='版式、抬头、标识及印章布局描述')
    style_layout: Literal['unknown', 'printed_grid', 'printed_list', 'handwritten', 'other'] = Field(default='unknown', title='菜单版式类别')
    style_heading: str = Field(default='', max_length=200, title='菜单印刷标题原文')
    style_columns: str = Field(default='', max_length=300, title='印刷列名（按顺序用逗号分隔）')
    style_stamp: Literal['unknown', 'round', 'oval', 'square', 'none'] = Field(default='unknown', title='印章形状')


class AlcoholItem(Form):
    """领料单明细只记录原件事实；单价、容量及售价统一维护在酒水库。"""
    name: str = Field(default='', max_length=200, title='品种')
    specification: str = Field(default='', max_length=100, title='规格')
    quantity: Annotated[Decimal, Field(gt=0, le=10000, decimal_places=3)] | None = Field(default=None, title='领用数量')
    return_quantity: Annotated[Decimal, Field(ge=0, le=10000, decimal_places=3)] | None = Field(default=None, title='退回数量')
    evidence: str = Field(default='', max_length=1000, title='原文位置／判断依据')


class Alcohol(Document):
    department: str = Field(default='', max_length=200, title='领用部门')
    reception_reference: str = Field(default='', max_length=200, title='接待单位')
    issued_on: date | None = Field(default=None, title='领用日期')
    items: list[AlcoholItem] = Field(default_factory=list, max_length=100, title='酒水明细（不自动计算退回扣减）')


class WineWrite(Form):
    """酒水库基准数据；品种与规格共同定位限价与价格依据。"""
    name: str = Field(min_length=1, max_length=200, title='品种')
    specification: str = Field(default='', max_length=100, title='规格')
    kind: Literal['white', 'red', 'other'] = Field(default='other', title='酒水类型')
    bottle_ml: Annotated[Decimal, Field(gt=0, le=100000)] | None = Field(default=None, title='单瓶容量（毫升）')
    bottle_price: Money | None = Field(default=None, title='单瓶售价')
    enabled: bool = Field(default=True, title='启用')
    notes: str = Field(default='', max_length=1000, title='备注')


class WineEdit(WineWrite):
    version: int = Field(ge=1, title='版本号')


class WineEntry(WineEdit):
    id: int
    updated_at: datetime


class Supplement(Document):
    description: str = Field(default='', max_length=4000, title='说明／备案内容')


DOCUMENT_TYPES = {'application': Application, 'invoice': Invoice, 'menu': Menu, 'alcohol': Alcohol, 'supplement': Supplement, 'bundle': Supplement}


class ClaimInfo(Form):
    number: str = Field(default='', max_length=100, title='流程编号')
    department: str = Field(default='', max_length=100, title='部门')
    applicant: str = Field(default='', max_length=100, title='经办人')
    entity: str = Field(default='', max_length=200, title='报销主体名称')
    organization: str = Field(default='', max_length=200, title='接待单位')
    reception_date: date | None = Field(default=None, title='确认的实际接待日期')
    submitted_on: date | None = Field(default=None, title='报销流程发起日期')
    amount: Money | None = Field(default=None, title='本次报销餐费金额')
    actual_diners: Annotated[int, Field(gt=0, le=10000)] | None = Field(default=None, title='人工确认的实际总用餐人数（含陪同）')
    stock_alcohol: Answer = Field(default='unknown', title='是否领用公司酒水')
    external_alcohol: Money | None = Field(default=None, title='额外应计酒水金额（菜单已含的不能重复计入，无则填0）')
    approvals_confirmed: bool = Field(default=False, title='已人工确认所有必要审批节点')
    summary_count: Count | None = Field(default=None, title='报销摘要中的人数')
    summary_scope: Literal['unknown', 'guests', 'total'] = Field(default='unknown', title='摘要人数含义')
    special_required: Answer = Field(default='unknown', title='是否提及特殊审批／备案')
    independent_events: Annotated[int, Field(ge=1, le=100)] | None = Field(default=None, title='确认的独立接待次数')
    recipient_type: Literal['unknown', 'eligible', 'prohibited', 'municipal_soe'] = Field(default='unknown', title='核实的接待对象性质')
    meal_type: Literal['unknown', 'working', 'banquet'] = Field(default='unknown', title='用餐性质')
    venue: str = Field(default='', max_length=200, title='实际接待场所')
    venue_type: Literal['unknown', 'designated', 'other', 'prohibited'] = Field(default='unknown', title='核实的场所类型')
    verification_basis: str = Field(default='', max_length=4000, title='人员、场所、接待次数等人工判断依据')


class ClaimWrite(Form):
    version: int = Field(ge=1)
    info: ClaimInfo


class PageWrite(Form):
    version: int = Field(ge=1)
    kind: Kind
    group: str = Field(default='1', min_length=1, max_length=80, title='同一餐次／菜单对应组')
    data: dict
    reviewed: bool = False
    active: bool = True


class Version(Form):
    version: int = Field(ge=1)


class ApplicationPageEdit(Form):
    id: int = Field(ge=1)
    data: Application


class ApplicationPagesWrite(Version):
    pages: list[ApplicationPageEdit] = Field(min_length=1,max_length=120)


class MaterialReviewWrite(Version):
    skip_reason: str = Field(default='',max_length=2000)
    confirm_all: bool = Field(default=False, description='人工一次确认全部有效申请页并审核')


class MaterialNoteWrite(Version):
    review_id: int = Field(ge=1)
    note: str = Field(max_length=4000)


class Decision(Form):
    version: int = Field(ge=1)
    finding_key: str = Field(min_length=1, max_length=100)
    outcome: Literal['confirmed', 'explained', 'corrected', 'waiting', 'limited']
    note: str = Field(min_length=1, max_length=4000)


class Finding(Form):
    key: str
    rule: str
    title: str
    status: Literal['pass', 'issue', 'review', 'na', 'incomplete']
    message: str
    source: str
    suggestion: str = '请对照原件核实，必要时修正数据并重新审核。'
    pages: list[int] = Field(default_factory=list)
    related_claims: list[int] = Field(default_factory=list)
    attention: bool = False
    limitation: bool = False
    requires_correction: bool = False
    ai_type: str | None = None


class ClaimSummary(Form):
    id: int
    version: int
    status: str
    info: ClaimInfo
    updated_at: datetime


class PageResponse(Form):
    id: int
    file_id: int
    filename: str
    page_number: int
    kind: Kind
    group: str
    data: dict
    original: dict | None
    reviewed: bool
    active: bool
    recognition_error: str | None


class AuditResponse(Form):
    id: int
    version: int
    rule_version: str
    policy: dict
    findings: list[Finding]
    decisions: dict
    created_at: datetime
    opinion: str = ''
    scope: str = 'overall'
    ai_status: str | None = None
    ai_metadata: dict = Field(default_factory=dict)
    can_decide: bool = False
    stale: bool = False
    limitations: list[str] = Field(default_factory=list)


class MaterialReviewResponse(Form):
    id: int
    kind: MaterialKind
    stale: bool
    skipped: bool
    opinion: str
    note: str
    findings: list[Finding]
    created_at: datetime


class ClaimDetail(ClaimSummary):
    pages: list[PageResponse]
    audits: list[AuditResponse]
    events: list[dict]
    stale: bool
    materials_confirmed: bool
    confirmed_at: datetime | None
    confirmation_issues: list[str]
    info_origins: dict
    material_reviews: dict[str,MaterialReviewResponse]
    overall_issues: list[str]


class ClaimList(Form):
    items: list[ClaimSummary]
    total: int
