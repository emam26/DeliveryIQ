// Power BI Desktop Advanced Editor source blocks.
// Create text parameter BIExportFolder pointing to ONE reviewed BI export folder.
// Create named queries in the sequence below. Run the Python hash/reconciliation
// gate first; M checks identity/status but does not replace SHA-256 verification.

// Query: BIManifest
let
    M = Json.Document(File.Contents(BIExportFolder & "/manifest.json")),
    P = M[provenance],
    StatusOK = List.Contains({"Passed","Warning"},P[validation_status]),
    RequiredFiles = {"commercial_order.csv","commercial_item.csv","commercial_growth.csv",
        "commercial_category.csv","commercial_state.csv","customer_cohort.csv",
        "customer_segments.csv","customer_repeat.csv","category_pareto.csv",
        "delivery_stages.csv","stage_summary.csv","stage_exclusions.csv","order_demand.csv",
        "bi_checks.csv"},
    Names = List.Transform(M[files], each _[filename]),
    Check = if StatusOK and List.Count(Names)=List.Count(RequiredFiles)
        and List.IsEmpty(List.Difference(RequiredFiles,Names))
        then M else error "BI manifest is not a complete validated export"
in
    Check

// Query: ReadBI (function, disable load)
(name as text) as table =>
let
    Entry = List.Select(BIManifest[files], each _[filename]=name),
    Source = if List.Count(Entry)=1 then
        Csv.Document(File.Contents(BIExportFolder & "/" & name),
            [Delimiter=",",Encoding=65001,QuoteStyle=QuoteStyle.Csv])
        else error "File not present in BI manifest",
    Headers = Table.PromoteHeaders(Source,[PromoteAllScalars=true]),
    Rows = if Table.RowCount(Headers)=Entry{0}[row_count] then Headers
        else error "BI export row count mismatch",
    Normalized = Table.TransformColumns(Rows,
        List.Transform(Table.ColumnNames(Rows),(col)=>{col,
            each if _=null or _="" then null else _,type nullable text}))
in Normalized

// Query: ToBit (function, disable load)
(value as nullable text) as nullable logical =>
let
    s = if value=null then "" else Text.Lower(Text.Trim(value))
in
    if s="" then null else if List.Contains({"1","true"},s) then true
    else if List.Contains({"0","false"},s) then false
    else error "Invalid boolean value"

// Query: FactOrder
let
    Raw = ReadBI("commercial_order.csv"),
    Typed = Table.TransformColumnTypes(Raw,{{"order_id",type text},
        {"customer_unique_id",type text},{"customer_state",type text},
        {"purchase_month",type date},{"order_purchase_timestamp",type datetime},
        {"item_count",Int64.Type},{"commercial_exclusion",type text},
        {"merchandise_value",Currency.Type},{"freight_value",Currency.Type}},"en-US"),
    Flags = Table.TransformColumns(Typed,{{"is_delivered",ToBit,type logical},
        {"is_delivery_eligible",ToBit,type logical},{"is_late",ToBit,type logical}}),
    Distinct = if Table.RowCount(Flags)=Table.RowCount(Table.Distinct(Flags,{"order_id"}))
        then Flags else error "FactOrder grain violation",
    State = Table.TransformColumns(Distinct,{{"customer_state",
        each if _=null or Text.Trim(_)="" then "(Missing state)" else _,type text},
        {"customer_unique_id",each if _=null or Text.Trim(_)="" then null else _,type text}}),
    DateKey = Table.AddColumn(State,"purchase_date",
        each if [order_purchase_timestamp]=null then null else Date.From([order_purchase_timestamp]),type date),
    Eligible = Table.AddColumn(DateKey,"commercial_eligible",
        each [commercial_exclusion]=null or [commercial_exclusion]="",type logical),
    StageRaw = ReadBI("delivery_stages.csv"),
    Stage = Table.TransformColumnTypes(
        Table.SelectColumns(StageRaw,{"order_id","stage_exclusion","approval_hours","dispatch_hours","transit_hours"}),
        {{"order_id",type text},{"stage_exclusion",type text},{"approval_hours",type number},
         {"dispatch_hours",type number},{"transit_hours",type number}},"en-US"),
    Joined = Table.NestedJoin(Eligible,{"order_id"},Stage,{"order_id"},"stage",JoinKind.LeftOuter),
    Matched = if List.AllTrue(List.Transform(Joined[stage],each Table.RowCount(_)=1))
        and Table.RowCount(Stage)=Table.RowCount(Eligible) then Joined else error "Stage/order grain mismatch",
    Expanded = Table.ExpandTableColumn(Matched,"stage",
        {"stage_exclusion","approval_hours","dispatch_hours","transit_hours"}),
    StageFlag = Table.AddColumn(Expanded,"stage_eligible",
        each [stage_exclusion]=null or [stage_exclusion]="",type logical)
in StageFlag

// Query: FactItem
let
    Raw = ReadBI("commercial_item.csv"),
    Typed = Table.TransformColumnTypes(Raw,{{"order_id",type text},{"order_item_id",Int64.Type},
        {"product_id",type text},{"seller_id",type text},{"category",type text},
        {"price",Currency.Type},{"freight_value",Currency.Type}},"en-US"),
    Flags = Table.TransformColumns(Typed,{{"is_valid",ToBit,type logical}}),
    EligibleOrders = Table.SelectColumns(Table.SelectRows(FactOrder,each [commercial_eligible]=true),
        {"order_id","purchase_date","customer_state","customer_unique_id"}),
    ValidItems = Table.SelectRows(Flags,each [is_valid]=true),
    Joined = Table.NestedJoin(ValidItems,{"order_id"},EligibleOrders,{"order_id"},"order",JoinKind.Inner),
    Expanded = Table.ExpandTableColumn(Joined,"order",{"purchase_date","customer_state","customer_unique_id"}),
    Grain = if Table.RowCount(Expanded)=Table.RowCount(Table.Distinct(Expanded,{"order_id","order_item_id"}))
        then Expanded else error "FactItem grain violation"
in Grain

// Query: DimDate
let
    Dates = List.RemoveNulls(FactOrder[purchase_date]),
    First = Date.StartOfYear(List.Min(Dates)),
    Last = Date.EndOfYear(List.Max(Dates)),
    Days = List.Dates(First,Duration.Days(Last-First)+1,#duration(1,0,0,0)),
    T = Table.FromList(Days,Splitter.SplitByNothing(),{"Date"}),
    Typed = Table.TransformColumnTypes(T,{{"Date",type date}}),
    Year = Table.AddColumn(Typed,"Year",each Date.Year([Date]),Int64.Type),
    Month = Table.AddColumn(Year,"MonthNumber",each Date.Month([Date]),Int64.Type),
    Period = Table.AddColumn(Month,"YearMonth",each Date.ToText([Date],"yyyy-MM"),type text),
    Sort = Table.AddColumn(Period,"YearMonthSort",each [Year]*100+[MonthNumber],Int64.Type)
in Sort

// Query: DimState
Table.Distinct(Table.SelectColumns(FactOrder,{"customer_state"}))

// Query: DimCategory
Table.Distinct(Table.SelectColumns(FactItem,{"category"}))

// Query: DimSeller (private)
Table.Distinct(Table.SelectColumns(FactItem,{"seller_id"}))

// Query: DimProduct (private)
Table.Distinct(Table.SelectColumns(FactItem,{"product_id"}))

// Query: CustomerCohort (disconnected snapshot aggregate)
Table.TransformColumnTypes(ReadBI("customer_cohort.csv"),{
    {"cohort_month",type date},{"month_offset",Int64.Type},{"cohort_size",Int64.Type},
    {"active_customers",Int64.Type}},"en-US")

// Query: CustomerSegments (disconnected historical as-of aggregate)
Table.TransformColumnTypes(ReadBI("customer_segments.csv"),{
    {"as_of_date",type date},{"segment",type text},{"value_band",type text},
    {"customers",Int64.Type},{"orders",Int64.Type},{"merchandise_value_brl",Currency.Type}},"en-US")

// Query: OrderDemand (disconnected, forecast series)
let
    T = Table.TransformColumnTypes(ReadBI("order_demand.csv"),{
        {"purchase_month",type date},{"orders_placed",Int64.Type}},"en-US"),
    F = Table.TransformColumns(T,{{"interior_month",ToBit,type logical}})
in F

// Query: BIChecks (disconnected)
let
    T=Table.TransformColumnTypes(ReadBI("bi_checks.csv"),
        {{"check_id",type text},{"difference",Currency.Type}},"en-US"),
    C=if Table.RowCount(T)=7 and List.AllTrue(List.Transform(T[difference],each _=0))
        then T else error "BI reconciliation gate failed"
in C
