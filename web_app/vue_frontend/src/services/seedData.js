export function createSeedData() {
  return {
    session: [{ authenticated: false, username: '', role: 'doctor', remember: false }],
    patients: [
      {
        id: 'patient-demo-001',
        medicalNo: 'CS-2026-001',
        name: 'Lin Mei',
        age: 42,
        phone: '13800000001',
        hpvTct: 'HPV positive, TCT ASC-US',
        followUpStatus: 'pending',
        createdAt: '2026-07-01T08:00:00.000Z',
        updatedAt: '2026-07-16T09:30:00.000Z'
      },
      {
        id: 'patient-demo-002',
        medicalNo: 'CS-2026-002',
        name: 'Wang Yan',
        age: 37,
        phone: '13800000002',
        hpvTct: 'Routine follow-up',
        followUpStatus: 'completed',
        createdAt: '2026-07-03T08:00:00.000Z',
        updatedAt: '2026-07-15T10:00:00.000Z'
      }
    ],
    records: [
      {
        id: 'record-demo-001',
        patientId: 'patient-demo-001',
        patientName: 'Lin Mei',
        medicalNo: 'CS-2026-001',
        prediction: 1,
        predictionLabel: 'Abnormal',
        normalProb: 0.16,
        abnormalProb: 0.84,
        inferenceTime: 0.82,
        imageCount: 4,
        thumbnails: [],
        createdAt: '2026-07-16T09:30:00.000Z'
      }
    ],
    users: [
      {
        id: 'user-admin',
        username: 'admin',
        displayName: 'System Admin',
        role: 'admin',
        department: 'Administration',
        password: '123456',
        enabled: true,
        createdAt: '2026-07-01T08:00:00.000Z',
        lastLoginAt: null
      },
      {
        id: 'user-doctor',
        username: 'doctor',
        displayName: 'Screening Doctor',
        role: 'doctor',
        department: 'Gynecology',
        password: '123456',
        enabled: true,
        createdAt: '2026-07-01T08:00:00.000Z',
        lastLoginAt: null
      }
    ],
    modelSettings: [{
      id: 'model-settings',
      modelName: 'Cervical Screening Classifier',
      version: 'v1.0.0',
      abnormalThreshold: 0.5,
      minimumImages: 3,
      maximumImages: 4,
      updatedAt: '2026-07-01T08:00:00.000Z',
      updatedBy: 'admin'
    }],
    logs: [{
      id: 'log-demo-001',
      timestamp: '2026-07-16T09:30:00.000Z',
      username: 'admin',
      role: 'admin',
      module: 'system',
      action: 'seed-data',
      status: 'success',
      detail: 'Demo data initialized'
    }],
    profile: [{
      id: 'profile-user-doctor',
      userId: 'user-doctor',
      displayName: 'Screening Doctor',
      department: 'Gynecology',
      updatedAt: '2026-07-01T08:00:00.000Z'
    }, {
      id: 'profile-user-admin',
      userId: 'user-admin',
      displayName: 'System Admin',
      department: 'Administration',
      updatedAt: '2026-07-01T08:00:00.000Z'
    }],
    screeningPrefill: []
  }
}
