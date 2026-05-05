export type InstanceState = "running" | "stopped" | "pending" | "stopping";

export type EC2Instance = {
  InstanceId: string;
  Name: string;
  InstanceType: string;
  State: InstanceState;
  LaunchTime: string;
  AvailabilityZone: string;
  Environment: string;
  Owner: string;
  HourlyRate: number;
  AvgCPU: number;
  NetworkInMB?: number;
  Tags?: Record<string, string>;
};

export type EBSVolume = {
  VolumeId: string;
  Name: string;
  Size: number;
  VolumeType: string;
  Status: string;
  CreateTime: string;
  MonthlyRatePerGb: number;
  Encrypted?: boolean;
};

export type RDSInstance = {
  DBInstanceIdentifier: string;
  Engine: string;
  DBInstanceClass: string;
  DBInstanceStatus: string;
  Environment: string;
  HourlyRate: number;
  AvgCPU: number;
  AllocatedStorage: number;
};

export type LambdaFunction = {
  FunctionName: string;
  Runtime: string;
  MemorySize: number;
  Invocations: number;
  AvgDurationMs?: number;
  MonthlyCost?: number;
};

export type ResourceType = "EC2" | "EBS" | "RDS" | "Lambda";

export type Recommendation = {
  ResourceID: string;
  ResourceType: ResourceType;
  ResourceName: string;
  Reason: string;
  Action: string;
  Risk: "Low" | "Medium" | "High";
  EstimatedMonthlySavings: number;
  GeneratedTimestamp: string;
  Priority?: number;
  Metrics?: Record<string, number>;
};

export type ActionResult = {
  ResourceId: string;
  ResourceName?: string;
  ResourceType: ResourceType;
  ActionType: string;
  Status: "Success" | "Simulated" | "DryRun" | "Failed";
  EstimatedSavings: number;
  Timestamp: string;
  SnapshotId?: string;
  Message?: string;
};

export type UtilizationSummary = {
  Active: number;
  Idle: number;
  Stopped: number;
  Unattached: number;
};

export type Snapshot = {
  account_id: string;
  region: string;
  instances: EC2Instance[];
  ec2_metrics: Record<string, number>;
  ebs_volumes: EBSVolume[];
  rds_instances: RDSInstance[];
  lambda_functions: LambdaFunction[];
  utilization_summary: UtilizationSummary;
  service_costs: Record<string, number>;
  policy: {
    idle_cpu_threshold: number;
    rds_cpu_threshold: number;
    lookback_days: number;
    resource_types: ResourceType[];
  };
};

export type RunSummary = {
  TotalSpend: number;
  TotalEstimatedSavings: number;
  RecommendationsCount: number;
  ActionsCount: number;
  SuccessfulActions: number;
  FailedActions: number;
  TopCostDrivers: [string, number][];
};

export type RunResult = {
  ExecutionMode: string;
  Source: string;
  RequestId: string;
  ReportPath: string;
  CsvReportPath: string;
  ReportURL: string;
  summary: RunSummary;
  service_costs: Record<string, number>;
  utilization_summary: UtilizationSummary;
  recommendations: Recommendation[];
  action_results: ActionResult[];
  audit_records: unknown[];
  policy: Snapshot["policy"];
};
