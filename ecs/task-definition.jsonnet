// Self-study configuration: placeholders only; no application image is pulled.
local lab = import 'lab.json';
{
  family: lab.name,
  networkMode: 'awsvpc',
  requiresCompatibilities: ['FARGATE'],
  cpu: '256',
  memory: '512',
  runtimePlatform: { cpuArchitecture: 'X86_64', operatingSystemFamily: 'LINUX' },
  executionRoleArn: 'arn:aws:iam::' + lab.account_id + ':role/ecs-study-task-execution',
  taskRoleArn: 'arn:aws:iam::' + lab.account_id + ':role/ecs-study-app',
  containerDefinitions: [{
    name: 'api',
    image: lab.image,
    essential: true,
    user: '10001:10001',
    readonlyRootFilesystem: true,
    linuxParameters: { capabilities: { drop: ['ALL'] } },
    stopTimeout: 30,
    portMappings: [{ containerPort: 8080, protocol: 'tcp', name: 'http', appProtocol: 'http' }],
    environment: [{ name: 'APP_ENV', value: 'lab' }, { name: 'PORT', value: '8080' }],
    mountPoints: [{ sourceVolume: 'scratch', containerPath: '/tmp', readOnly: false }],
    logConfiguration: {
      logDriver: 'awslogs',
      options: {
        'awslogs-group': '/ecs/' + lab.name,
        'awslogs-region': lab.region,
        'awslogs-stream-prefix': 'api',
        mode: 'non-blocking',
        'max-buffer-size': '1m',
      },
    },
  }],
  volumes: [{ name: 'scratch' }],
  tags: [{ key: 'Purpose', value: 'self-study-lab' }],
}
